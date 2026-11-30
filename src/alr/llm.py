"""LLM access: local Ollama by default, any OpenAI-compatible endpoint optionally, with schema validation.

Two things matter for a system whose output must be auditable:

* **Caching.** Every call is cached on disk keyed by (backend, model, options, prompt), so a run resumes
  exactly where it stopped and a re-run costs nothing. Experiments are reproducible at temperature 0.
* **Schema validation with bounded retries.** Agents that extract structured facts must return valid JSON
  of a known shape. An invalid response is retried with the validation error appended to the prompt, up to
  a limit; after that the failure is recorded in the trace rather than silently papered over.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

import requests
from jsonschema import Draft202012Validator

_FENCE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.S)


class LLMError(RuntimeError):
    pass


SCHEMA_MARKERS = {"properties", "required", "additionalProperties", "$schema", "minItems", "enum"}


def looks_like_schema(value: Any, target: dict) -> bool:
    """True when the model echoed the schema back instead of an instance of it.

    A JSON Schema carries keys like "properties"/"required"/"type" at the top level. If the target schema
    does not itself declare those as properties, their presence means we got the schema, not the data.
    Small models do this routinely, and the generic validation error does not make the mistake obvious
    enough for them to recover, so it is detected and named explicitly.
    """
    if not isinstance(value, dict):
        return False
    expected = set(target.get("properties", {}))
    if (SCHEMA_MARKERS & set(value)) - expected:
        return True
    return value.get("type") in ("object", "array") and "type" not in expected


def trim_overlong_strings(value: Any, errors: list, schema: dict,
                          validator: "Draft202012Validator") -> Any | None:
    """Shorten string fields that only violate maxLength, instead of discarding the whole reply.

    The bounded fields are quotes and one-line reasons. A model that returns a 900-character quote has
    given correct content in an over-long form, and the field is stored truncated downstream anyway, so
    cutting it is faithful. Returns None unless every error was a maxLength violation AND the trimmed
    value then validates, so this can never admit content that is wrong rather than merely verbose.
    """
    if not errors or any(e.validator != "maxLength" for e in errors):
        return None
    import copy
    out = copy.deepcopy(value)
    for e in errors:
        target = out
        for key in list(e.path)[:-1]:
            target = target[key]
        last = list(e.path)[-1]
        limit = e.validator_value
        text = target[last]
        if not isinstance(text, str):
            return None
        target[last] = text[:limit].rstrip()
    return out if not list(validator.iter_errors(out)) else None


def coerce_envelope(value: Any, schema: dict, validator: "Draft202012Validator") -> Any:
    """Wrap or unwrap a one-property envelope when the model got the contents right but the shape wrong.

    Smaller models often return the inner list directly (`[{...}, {...}]`) when the schema wants
    `{"gaps": [{...}, {...}]}`, or wrap a value in a single key when the schema wants it bare. The
    extracted content is correct in both cases and rejecting it wastes a whole generation, so the shape is
    repaired here. The repair is only accepted if the result actually validates, so nothing invalid slips
    through: this is strictly a shape fix, never a content fix.
    """
    # model returned a bare array; schema wants an object with exactly one array property
    if isinstance(value, list) and schema.get("type") == "object":
        array_props = [k for k, v in (schema.get("properties") or {}).items()
                       if (v.get("type") == "array")]
        if len(array_props) == 1:
            candidate = {array_props[0]: value}
            if not list(validator.iter_errors(candidate)):
                return candidate
    # model wrapped the answer in a single key; schema wants the bare value
    if isinstance(value, dict) and len(value) == 1 and schema.get("type") != "object":
        inner = next(iter(value.values()))
        if not list(validator.iter_errors(inner)):
            return inner
    return value


def skeleton(schema: dict):
    """A minimal valid-shaped example for a schema, used to show the model the shape we want."""
    t = schema.get("type")
    if isinstance(t, list):
        t = next((x for x in t if x != "null"), "string")
    if t == "object":
        props = schema.get("properties", {})
        keys = schema.get("required") or list(props)
        return {k: skeleton(props.get(k, {})) for k in keys}
    if t == "array":
        return [skeleton(schema.get("items", {"type": "string"}))]
    if t == "integer":
        return 0
    if t == "number":
        return 0.0
    if t == "boolean":
        return True
    if schema.get("enum"):
        return schema["enum"][0]
    return "..."


def looks_truncated(text: str) -> bool:
    """True when a reply was cut off mid-JSON by the token limit.

    A truncated reply is a different failure from a malformed one: the model was doing the right thing and
    simply ran out of room, so the retry has to ask for brevity rather than for a correction.
    """
    t = text.strip()
    if not t or t[0] not in "{[":
        return False
    depth = 0
    in_str = False
    esc = False
    for ch in t:
        if esc:
            esc = False
            continue
        if in_str:
            if ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
    return in_str or depth > 0


def close_json(text: str) -> str | None:
    """Add the delimiters a reply is missing at the end, if that is all that is wrong.

    Small models very often emit a complete JSON body and then stop without the final `}`. Observed
    repeatedly from llama3.2:3b at ~150-400 characters, far short of any token limit. Throwing the whole
    generation away over a missing brace is wasteful, and re-asking usually reproduces the same omission.

    This only ever *appends* closing delimiters, never changes the content, and the caller still validates
    the parsed value against the schema, so a repaired reply is held to exactly the same standard.
    Returns None when the text is damaged in any other way.
    """
    stack: list[str] = []
    in_str = False
    esc = False
    for ch in text:
        if esc:
            esc = False
            continue
        if in_str:
            if ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]":
            if not stack or stack[-1] != ch:
                return None          # mismatched, not merely unfinished
            stack.pop()
    if not stack and not in_str:
        return None                  # nothing missing; the problem is elsewhere
    repaired = text + ('"' if in_str else "") + "".join(reversed(stack))
    try:
        json.loads(repaired)
    except json.JSONDecodeError:
        return None
    return repaired


def extract_json(text: str) -> Any:
    """Pull a JSON value out of a model response, tolerating code fences, prose and missing delimiters."""
    text = text.strip()
    m = _FENCE.search(text)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # The outermost JSON value embedded in prose ("Sure! {...} hope that helps"). Only a match that starts
    # at the FIRST bracket is acceptable: trying "{" before "[" would match the inner object of
    # `[{"a": 1}` and silently return that fragment, dropping the surrounding array. If the outermost
    # value does not close, fall through to the delimiter repair below rather than returning a fragment.
    first = sorted((text.find(o), o, c) for o, c in (("{", "}"), ("[", "]")) if text.find(o) >= 0)
    if first:
        i, _opener, closer = first[0]
        j = text.rfind(closer)
        if 0 <= i < j:
            try:
                return json.loads(text[i:j + 1])
            except json.JSONDecodeError:
                pass
    # a reply that stops before its closing delimiters, which small models do constantly
    start = min((i for i in (text.find("{"), text.find("[")) if i >= 0), default=-1)
    if start >= 0:
        repaired = close_json(text[start:])
        if repaired is not None:
            return json.loads(repaired)
    raise LLMError(f"no JSON found in response: {text[:200]!r}")


class LLM:
    def __init__(self, model: str, cache_path: str | Path, backend: str | None = None,
                 temperature: float = 0.0, num_ctx: int = 8192, num_predict: int = 1024,
                 seed: int = 0, max_retries: int = 3, trace=None, client=None):
        self.model = model
        self.backend = backend or os.environ.get("LLM_BACKEND", "ollama")
        self.opts = {"temperature": temperature, "num_ctx": num_ctx, "num_predict": num_predict, "seed": seed}
        self.max_retries = max_retries
        self.trace = trace
        self.client = client            # injectable callable(system, user) -> str, used by tests
        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache: dict[str, str] = {}
        if self.cache_path.exists():
            for line in self.cache_path.read_text().splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.cache[rec["key"]] = rec["response"]
        self._lock = threading.Lock()

    def _key(self, system: str, user: str) -> str:
        blob = json.dumps([self.backend, self.model, self.opts, system, user], sort_keys=True)
        return hashlib.sha1(blob.encode()).hexdigest()

    def _call_backend(self, system: str, user: str) -> str:
        if self.client is not None:
            return self.client(system, user)
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        if self.backend == "openai":
            url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
            r = requests.post(url, timeout=600,
                              headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                              json={"model": self.model, "messages": msgs,
                                    "temperature": self.opts["temperature"],
                                    "max_tokens": self.opts["num_predict"], "seed": self.opts["seed"]})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        body = {"model": self.model, "messages": msgs, "stream": False, "options": self.opts}
        if self.model.startswith("qwen3"):
            body["think"] = False       # these models otherwise emit a long reasoning preamble
        r = requests.post(f"{host}/api/chat", json=body, timeout=900)
        r.raise_for_status()
        return r.json()["message"]["content"]

    def complete(self, system: str, user: str, agent: str = "llm", action: str = "complete") -> str:
        """A plain text completion, cached."""
        key = self._key(system, user)
        if key in self.cache:
            return self.cache[key]
        t0 = time.time()
        resp = self._call_backend(system, user).strip()
        with self._lock:
            self.cache[key] = resp
            with self.cache_path.open("a") as f:
                f.write(json.dumps({"key": key, "response": resp}) + "\n")
        if self.trace:
            self.trace.record(agent, action, {"system": system, "user": user}, {"response": resp},
                              model=self.model, seconds=time.time() - t0)
        return resp

    def structured(self, system: str, user: str, schema: dict, agent: str = "llm",
                   action: str = "structured") -> Any:
        """A JSON completion validated against `schema`, retried with the error fed back.

        Raises LLMError after `max_retries` attempts; the trace records every attempt.
        """
        validator = Draft202012Validator(schema)
        prompt = (user
                  + "\n\nReply with JSON only: a single JSON value that CONFORMS to the schema below. "
                    'Do not reply with the schema itself, and do not use "properties", "required" or '
                    '"type" as keys. Output only the JSON value, with no commentary.\n\nSchema:\n'
                  + json.dumps(schema, indent=1)
                  + "\n\nSkeleton of a valid reply (replace the placeholder values, keep the shape):\n"
                  + json.dumps(skeleton(schema), indent=1))
        last_error = ""
        t0 = time.time()
        for attempt in range(1, self.max_retries + 1):
            ask = prompt if attempt == 1 else (
                prompt + f"\n\nYour previous reply was rejected: {last_error}\nReturn corrected JSON only.")
            raw = self.complete(system, ask, agent=agent, action=f"{action}:attempt{attempt}")
            try:
                value = extract_json(raw)
                if looks_like_schema(value, schema):
                    # Small models routinely echo the schema back. The generic validation error does not
                    # make that obvious enough for them to recover, so name the mistake directly.
                    last_error = ("you returned the JSON *schema* instead of a JSON value conforming to it. "
                                  "Return an object whose keys are "
                                  f"{sorted(schema.get('properties', {}))}, filled with real values.")
                    continue
                value = coerce_envelope(value, schema, validator)
                errors = sorted(validator.iter_errors(value), key=lambda e: list(e.path))
                if errors:
                    trimmed = trim_overlong_strings(value, errors, schema, validator)
                    if trimmed is not None:
                        value, errors = trimmed, []
                if not errors:
                    if self.trace:
                        self.trace.record(agent, action, {"user": user},
                                          {"value": value, "ok": True}, model=self.model,
                                          seconds=time.time() - t0, attempts=attempt)
                    return value
                last_error = "; ".join(f"{list(e.path)}: {e.message}" for e in errors[:4])
            except LLMError as e:
                if looks_truncated(raw):
                    last_error = ("your reply was cut off before the JSON ended (the token limit was "
                                  "reached). Reply again, much shorter: keep every text field under 200 "
                                  "characters and quote only a short span.")
                else:
                    last_error = str(e)
        if self.trace:
            self.trace.record(agent, action, {"user": user}, {"ok": False}, model=self.model,
                              seconds=time.time() - t0, attempts=self.max_retries, error=last_error)
        raise LLMError(f"{agent}.{action}: schema validation failed after {self.max_retries} attempts: "
                       f"{last_error}")
