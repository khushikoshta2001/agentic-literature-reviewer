"""An append-only JSON trace of every agent step, so a review can be audited after the fact.

Every agent call records what went in, what came out, which model answered, how long it took, and whether a
schema validation or retry happened. The trace is the artefact that makes a claim in the final review
checkable: each claim carries the ids of the steps that produced it.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Step:
    step_id: str
    agent: str
    action: str
    inputs: dict[str, Any]
    outputs: dict[str, Any]
    model: str | None = None
    seconds: float = 0.0
    attempts: int = 1
    error: str | None = None
    parent: str | None = None
    started_at: str = ""
    children: list[str] = field(default_factory=list)


class Trace:
    """Collects steps and writes them to a JSONL file as they happen (so a crash keeps the history)."""

    def __init__(self, path: str | Path, run_id: str | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.steps: list[Step] = []
        self._lock = threading.Lock()
        self._stack: list[str] = []

    def record(self, agent: str, action: str, inputs: dict, outputs: dict, model: str | None = None,
               seconds: float = 0.0, attempts: int = 1, error: str | None = None) -> str:
        step = Step(step_id=f"{self.run_id}-{len(self.steps):04d}", agent=agent, action=action,
                    inputs=_shrink(inputs), outputs=_shrink(outputs), model=model,
                    seconds=round(seconds, 3), attempts=attempts, error=error,
                    parent=self._stack[-1] if self._stack else None,
                    started_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
        with self._lock:
            if step.parent:
                for s in self.steps:
                    if s.step_id == step.parent:
                        s.children.append(step.step_id)
                        break
            self.steps.append(step)
            with self.path.open("a") as f:
                f.write(json.dumps(asdict(step)) + "\n")
        return step.step_id

    class _Span:
        def __init__(self, trace: "Trace", step_id: str):
            self.trace, self.step_id = trace, step_id

        def __enter__(self) -> str:
            self.trace._stack.append(self.step_id)
            return self.step_id

        def __exit__(self, *exc) -> None:
            self.trace._stack.pop()

    def span(self, agent: str, action: str, inputs: dict | None = None) -> "_Span":
        """Group the steps made inside a `with` block under one parent step."""
        return Trace._Span(self, self.record(agent, action, inputs or {}, {"status": "started"}))

    def summary(self) -> dict:
        by_agent: dict[str, dict] = {}
        for s in self.steps:
            a = by_agent.setdefault(s.agent, {"steps": 0, "seconds": 0.0, "retries": 0, "errors": 0})
            a["steps"] += 1
            a["seconds"] = round(a["seconds"] + s.seconds, 2)
            a["retries"] += s.attempts - 1
            a["errors"] += bool(s.error)
        return {"run_id": self.run_id, "n_steps": len(self.steps),
                "total_seconds": round(sum(s.seconds for s in self.steps), 2), "by_agent": by_agent}

    def write_json(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(
            {"run_id": self.run_id, "summary": self.summary(), "steps": [asdict(s) for s in self.steps]},
            indent=1))


MAX_FIELD_CHARS = 4000


def _shrink(d: dict) -> dict:
    """Keep the trace readable: truncate very long strings but say how much was cut."""
    out = {}
    for k, v in (d or {}).items():
        if isinstance(v, str) and len(v) > MAX_FIELD_CHARS:
            out[k] = v[:MAX_FIELD_CHARS] + f"... [{len(v) - MAX_FIELD_CHARS} more chars]"
        else:
            out[k] = v
    return out
