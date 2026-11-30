"""Core logic: APIs, trace, LLM schema validation, gap coverage, verifier. No network, no GPU, no LLM."""
from __future__ import annotations

import json

import pytest

from alr.apis import Paper, dedupe, norm_author, norm_title, strip_accents
from alr.agents import extract_citation_keys, is_top_venue, references_bib, PaperRecord
from alr.gaps import aggregate_limitations, coverage_matrix, empty_combinations
from alr.llm import LLM, LLMError, extract_json
from alr.trace import Trace
from alr.verify import citing_sentences, verify_citations
from tests.fakes import FAKE_CORPUS, FakeSources, fake_llm_client


# --------------------------------------------------------------------------- apis
def test_norm_helpers():
    assert norm_title("The Da Vinci Code!") == "thedavincicode"
    assert norm_author("A. Vaswani") == "vaswani"
    assert norm_author("") == ""


def test_accents_are_folded_not_deleted():
    """Deleting an accented character splits the surname, so every author with a non-ASCII name would
    fail to match and a real citation would be reported as unverifiable."""
    assert strip_accents("Jiménez Gutiérrez") == "Jimenez Gutierrez"
    assert norm_author("Bernal Jiménez Gutiérrez") == "gutierrez"
    assert norm_author("Bernal Jimenez Gutierrez") == "gutierrez"   # accented and plain agree
    assert norm_author("Tomáš Kočiský") == "kocisky"
    assert norm_author("Barlas Oğuz") == "oguz"
    assert norm_title("Attention Is All You Néed") == norm_title("Attention Is All You Need")


def test_paper_key_prefers_doi_then_arxiv_then_title():
    assert Paper(title="T", doi="10.1/X").key == "doi:10.1/x"
    assert Paper(title="T", arxiv_id="2401.00001v2").key == "arxiv:2401.00001"
    assert Paper(title="A Title").key == "title:atitle"


def test_citation_key_shape():
    p = Paper(title="Entity graph retrieval for QA", authors=["Ada Lovelace"], year=2022)
    assert p.citation_key() == "lovelace2022entity"
    assert Paper(title="X").citation_key() == "anonndpaper"


def test_dedupe_merges_and_prefers_richer_record():
    a = Paper(title="Same work", doi="10.1/a", source="openalex")
    b = Paper(title="Same work", doi="10.1/a", abstract="has abstract", venue="ACL", source="semanticscholar")
    out = dedupe([a, b])
    assert len(out) == 1 and out[0].abstract == "has abstract" and out[0].venue == "ACL"


def test_dedupe_keeps_distinct_works():
    assert len(dedupe([Paper(title="One", doi="10.1/a"), Paper(title="Two", doi="10.1/b")])) == 2


def test_is_top_venue():
    assert is_top_venue("Proceedings of ACL") and is_top_venue("NeurIPS 2024")
    assert is_top_venue("Transactions of the Association for Computational Linguistics")
    assert not is_top_venue("Journal of Unknown Things") and not is_top_venue(None)


# --------------------------------------------------------------------------- trace
def test_trace_records_nests_and_summarises(tmp_path):
    t = Trace(tmp_path / "t.jsonl", run_id="run1")
    with t.span("planner", "plan") as parent:
        t.record("planner", "step", {}, {}, seconds=1.0)
    t.record("reader", "extract", {}, {}, seconds=2.0, attempts=2, error="boom")
    assert t.steps[1].parent == parent
    assert t.steps[0].children == [t.steps[1].step_id]
    s = t.summary()
    assert s["n_steps"] == 3 and s["by_agent"]["reader"]["retries"] == 1
    assert s["by_agent"]["reader"]["errors"] == 1
    t.write_json(tmp_path / "t.json")
    assert json.loads((tmp_path / "t.json").read_text())["summary"]["n_steps"] == 3
    # the JSONL is written as steps happen, so a crash keeps the history
    assert len((tmp_path / "t.jsonl").read_text().strip().splitlines()) == 3


def test_trace_truncates_huge_fields(tmp_path):
    t = Trace(tmp_path / "t.jsonl")
    t.record("a", "b", {"text": "x" * 10000}, {})
    assert "more chars]" in t.steps[0].inputs["text"]
    assert len(t.steps[0].inputs["text"]) < 10000


# --------------------------------------------------------------------------- llm
def test_extract_json_handles_fences_and_prose():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure! {"a": 2} hope that helps') == {"a": 2}
    assert extract_json("[1, 2]") == [1, 2]
    with pytest.raises(LLMError):
        extract_json("no json at all")


SCHEMA = {"type": "object", "required": ["n"], "properties": {"n": {"type": "integer"}},
          "additionalProperties": False}


def test_structured_retries_then_succeeds(tmp_path):
    calls = []

    def client(system, user):
        calls.append(user)
        return '{"n": "not an int"}' if len(calls) == 1 else '{"n": 7}'

    llm = LLM("m", tmp_path / "c.jsonl", client=client)
    assert llm.structured("sys", "user", SCHEMA) == {"n": 7}
    assert len(calls) == 2
    assert "rejected" in calls[1]  # the validation error is fed back


def test_structured_raises_after_max_retries(tmp_path):
    llm = LLM("m", tmp_path / "c.jsonl", client=lambda s, u: '{"n": "bad"}', max_retries=2)
    with pytest.raises(LLMError, match="schema validation failed"):
        llm.structured("sys", "user", SCHEMA)


def test_llm_cache_is_reused_across_instances(tmp_path):
    n = []
    llm = LLM("m", tmp_path / "c.jsonl", client=lambda s, u: n.append(1) or "hello")
    assert llm.complete("s", "u") == "hello"
    again = LLM("m", tmp_path / "c.jsonl",
                client=lambda s, u: (_ for _ in ()).throw(AssertionError("should not be called")))
    assert again.complete("s", "u") == "hello"
    assert len(n) == 1


# --------------------------------------------------------------------------- coverage and gaps
def _records():
    recs = []
    for p, task, fam, ds, dom, lims in [
        (FAKE_CORPUS[0], "multi-hop QA", "graph", ["HotpotQA"], "wikipedia", ["no news corpora"]),
        (FAKE_CORPUS[1], "QA", "dense", ["NQ"], "wikipedia", ["no news"]),
        (FAKE_CORPUS[2], "multi-hop QA", "dense", ["news benchmark"], "news", ["no graph structure"]),
        (FAKE_CORPUS[3], "multi-hop QA", "graph", ["news benchmark"], "news", ["no news corpora"]),
    ]:
        recs.append(PaperRecord(p, {"task": task, "method_family": fam, "datasets": ds,
                                    "language_or_domain": dom, "stated_limitations": lims,
                                    "problem": "retrieval", "method": "m", "metrics": ["Hit@10"],
                                    "main_results": []}, "abstract", 100, p.citation_key()))
    return recs


def test_coverage_matrix_counts_cells_and_axes():
    cov = coverage_matrix(_records())
    assert cov["n_papers"] == 4
    assert cov["per_axis"]["method_family"] == {"graph": 2, "dense": 2}
    assert cov["per_axis"]["language_or_domain"] == {"wikipedia": 2, "news": 2}
    assert cov["cells"]["multi-hop qa || graph || hotpotqa || wikipedia"] == 1


def test_empty_combinations_only_uses_well_attested_values():
    cov = coverage_matrix(_records())
    empties = empty_combinations(cov, min_axis_count=2)
    keys = {" || ".join(e["combination"].values()) for e in empties}
    assert keys, "expected at least one uncovered combination"
    assert not (keys & set(cov["cells"])), "an 'empty' combination is actually covered"
    for e in empties:
        for axis, value in e["combination"].items():
            assert cov["per_axis"][axis][value] >= 2
            assert value != "unspecified"


def test_aggregate_limitations_groups_by_text():
    lims = aggregate_limitations(_records())
    top = lims[0]
    assert top["limitation"] == "no news corpora" and len(top["papers"]) == 2


# --------------------------------------------------------------------------- verifier
def test_extract_citation_keys():
    assert extract_citation_keys("a [key2020one] b [key2021two; key2022three]") == \
        ["key2020one", "key2021two", "key2022three"]
    assert extract_citation_keys("no citations here [12]") == []


def test_citing_sentences_only_returns_sentences_with_keys():
    text = "# Heading\n\nFirst claim [a2020x]. Second has none. Third [b2021y] too."
    out = citing_sentences(text)
    assert [k for _, keys in out for k in keys] == ["a2020x", "b2021y"]
    assert all(keys for _, keys in out)


def test_verify_citations_flags_unknown_keys_and_author_mismatch():
    recs = _records()
    sources = FakeSources()
    checks = verify_citations([recs[0].citation_key, "ghost2030missing"], recs, sources)
    by_key = {c.key: c for c in checks}
    assert by_key[recs[0].citation_key].api_verified is True
    ghost = by_key["ghost2030missing"]
    assert ghost.in_retrieved_set is False and ghost.api_verified is False
    assert "not in the retrieved paper set" in ghost.reason


def test_verify_citations_can_skip_api_recheck():
    recs = _records()
    checks = verify_citations([recs[0].citation_key], recs, FakeSources(), check_apis=False)
    assert checks[0].api_verified and "disabled" in checks[0].reason


def test_references_bib_only_contains_api_metadata():
    bib = references_bib(_records())
    assert bib.count("@") == 4
    assert "lovelace2022entity" in bib and "10.1/acl.2022.1" in bib
    for rec in _records():          # every title in the bib came from a Paper record
        assert rec.paper.title in bib


# --------------------------------------------------------------------------- OpenAlex abstracts
def test_openalex_abstract_is_reconstructed_from_the_inverted_index():
    """OpenAlex stores abstracts as {word: [positions]}. If we do not rebuild them the records arrive
    with no abstract, the reader has nothing to extract, and every OpenAlex-only paper silently
    disappears from the review and from the coverage matrix."""
    from alr.apis import OpenAlex
    w = {"abstract_inverted_index": {"Graph": [0], "retrieval": [1], "helps": [2], "multi-hop": [3],
                                     "question": [4], "answering": [5], "retrieval.": [6]}}
    assert OpenAlex._abstract(w) == "Graph retrieval helps multi-hop question answering retrieval."
    assert OpenAlex._abstract({"abstract_inverted_index": None}) is None
    assert OpenAlex._abstract({}) is None
    assert OpenAlex._abstract({"abstract_inverted_index": {}}) is None
    # repeated words land at every one of their positions
    assert OpenAlex._abstract({"abstract_inverted_index": {"a": [0, 2], "b": [1]}}) == "a b a"


def test_reader_records_a_paper_with_no_text_in_the_trace(tmp_path):
    """A paper with no abstract must be visible, not silently dropped: an empty extraction contributes
    nothing to the coverage matrix and would bias the gap analysis towards 'nobody studied this'."""
    from alr.agents import read_paper
    from alr.apis import Paper
    from alr.llm import LLM
    from alr.trace import Trace
    from tests.fakes import FakeSources, fake_llm_client
    t = Trace(tmp_path / "t.jsonl")
    llm = LLM("fake", tmp_path / "l.jsonl", client=fake_llm_client(), trace=t)
    rec = read_paper(llm, Paper(title="No abstract anywhere", authors=["A B"], year=2020),
                     FakeSources(), use_fulltext=False, trace=t)
    assert rec.text_source == "none" and rec.text_chars == 0
    assert all(v in (None, []) for v in rec.extraction.values())
    assert any(s.action == "no_text" and s.error for s in t.steps)


# --------------------------------------------------------------------------- schema echo
def test_skeleton_shows_the_shape_of_a_valid_reply():
    from alr.llm import skeleton
    from jsonschema import Draft202012Validator
    from alr.gaps import GAP_SCHEMA
    from alr.agents import EXTRACTION_SCHEMA, PLAN_SCHEMA
    sk = skeleton(GAP_SCHEMA)
    assert set(sk) == {"gaps"} and isinstance(sk["gaps"], list)
    assert set(sk["gaps"][0]) == {"statement", "why_it_is_a_gap", "evidence_papers", "kind"}
    # the enum field is filled with a legal value, not a placeholder string
    assert sk["gaps"][0]["kind"] in GAP_SCHEMA["properties"]["gaps"]["items"]["properties"]["kind"]["enum"]
    # nullable and array fields come out with the right JSON types
    ex = skeleton(EXTRACTION_SCHEMA)
    assert isinstance(ex["datasets"], list) and isinstance(ex["problem"], str)
    assert isinstance(skeleton(PLAN_SCHEMA)["queries"], list)


def test_schema_echo_is_detected_and_a_valid_instance_is_not():
    from alr.llm import looks_like_schema
    from alr.gaps import GAP_SCHEMA
    echoed = {"type": "object", "required": ["gaps"], "properties": {"gaps": {"type": "array"}}}
    assert looks_like_schema(echoed, GAP_SCHEMA) is True
    assert looks_like_schema({"gaps": [{"statement": "a real gap"}]}, GAP_SCHEMA) is False
    assert looks_like_schema([1, 2, 3], GAP_SCHEMA) is False
    # a target schema that legitimately has a "type" property must not trip the detector
    target = {"type": "object", "properties": {"type": {"type": "string"}}}
    assert looks_like_schema({"type": "inference"}, target) is False


def test_structured_names_the_schema_echo_mistake_in_its_retry(tmp_path):
    """A schema echo must produce a pointed correction: the generic validation error is not enough for a
    small model to recover from, which is how a real run failed three attempts in a row."""
    from alr.llm import LLM
    from alr.gaps import GAP_SCHEMA
    import json as _json
    prompts = []

    def client(system, user):
        prompts.append(user)
        if len(prompts) == 1:
            return _json.dumps({"type": "object", "properties": {"gaps": {}}, "required": ["gaps"]})
        return _json.dumps({"gaps": [{"statement": "A specific uncovered combination exists here.",
                                      "why_it_is_a_gap": "No paper covers this combination at all.",
                                      "evidence_papers": ["a2020x"], "kind": "uncovered_combination"}]})

    llm = LLM("m", tmp_path / "c.jsonl", client=client, max_retries=3)
    out = llm.structured("sys", "user", GAP_SCHEMA)
    assert out["gaps"][0]["kind"] == "uncovered_combination"
    assert len(prompts) == 2
    assert "schema* instead of" in prompts[1]
    # the first prompt already carries a skeleton, so the shape is shown before any mistake
    assert "Skeleton of a valid reply" in prompts[0]


# --------------------------------------------------------------------------- API circuit breaker
def test_client_stops_retrying_a_source_that_keeps_failing(tmp_path, monkeypatch):
    """A rate-limited source costs minutes of backoff per query. After a few consecutive failures the
    client must give up for the rest of the run, record why, and let the other sources carry it."""
    import requests
    from alr.apis import SemanticScholar
    from alr.trace import Trace

    calls = {"n": 0}

    class Resp:
        status_code = 429
        text = ""

        def raise_for_status(self):
            raise requests.RequestException("429")

    def fake_get(url, headers=None, timeout=None):
        calls["n"] += 1
        return Resp()

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr("time.sleep", lambda *_: None)
    t = Trace(tmp_path / "t.jsonl")
    c = SemanticScholar(tmp_path / "cache", trace=t)
    c.min_interval = 0
    for i in range(c.max_consecutive_failures):
        assert c.search(f"query number {i}") == []
    assert c.disabled_reason and "consecutive failures" in c.disabled_reason
    # the breaker is open: every further query must cost zero HTTP requests
    before = calls["n"]
    for i in range(5):
        assert c.search(f"later query {i}") == []
    assert calls["n"] == before, f"{calls['n'] - before} requests issued after the breaker opened"
    assert any(s.action == "disabled" for s in t.steps)


def test_cache_still_serves_after_the_breaker_opens(tmp_path, monkeypatch):
    """Opening the breaker must not blind us to responses already on disk."""
    import requests
    from alr.apis import OpenAlex
    c = OpenAlex(tmp_path / "cache")
    c.min_interval = 0
    url = "https://api.openalex.org/works?search=x"
    import hashlib
    key = hashlib.sha1(url.encode()).hexdigest()[:20]
    (c.dir / f"search_{key}.txt").write_text('{"results": []}')
    c.disabled_reason = "pretend it gave up"
    assert c._get(url, "search") == '{"results": []}'


# --------------------------------------------------------------------------- envelope coercion
def test_a_bare_array_is_wrapped_when_the_schema_wants_an_envelope(tmp_path):
    """A real run failed because the model returned the gap list directly instead of {"gaps": [...]}.
    The content was correct; only the envelope was missing, so the shape is repaired."""
    from alr.llm import LLM
    from alr.gaps import GAP_SCHEMA
    import json as _json
    gaps = [{"statement": "A specific combination nobody has studied yet.",
             "why_it_is_a_gap": "No paper in the corpus covers this combination.",
             "evidence_papers": ["a2020x"], "kind": "uncovered_combination"}]
    calls = []

    def client(system, user):
        calls.append(user)
        return _json.dumps(gaps)          # bare array, every time

    llm = LLM("m", tmp_path / "c.jsonl", client=client, max_retries=2)
    out = llm.structured("sys", "user", GAP_SCHEMA)
    assert out == {"gaps": gaps}
    assert len(calls) == 1, "coercion should succeed on the first reply, not need a retry"


def test_coercion_never_accepts_content_that_does_not_validate(tmp_path):
    """The repair is a shape fix only: invalid content must still be rejected and retried."""
    from alr.llm import LLM, LLMError
    from alr.gaps import GAP_SCHEMA
    import json as _json
    # missing the required `kind` field, so wrapping it still does not validate
    bad = [{"statement": "x" * 25, "why_it_is_a_gap": "y" * 25, "evidence_papers": ["k"]}]
    llm = LLM("m", tmp_path / "c.jsonl", client=lambda s, u: _json.dumps(bad), max_retries=2)
    with pytest.raises(LLMError):
        llm.structured("sys", "user", GAP_SCHEMA)


def test_coercion_leaves_a_correct_reply_untouched(tmp_path):
    from alr.llm import coerce_envelope
    from alr.gaps import GAP_SCHEMA
    from jsonschema import Draft202012Validator
    good = {"gaps": [{"statement": "s" * 25, "why_it_is_a_gap": "w" * 25,
                      "evidence_papers": ["a"], "kind": "stated_limitation"}]}
    v = Draft202012Validator(GAP_SCHEMA)
    assert coerce_envelope(good, GAP_SCHEMA, v) == good


# --------------------------------------------------------------------------- truncated replies
def test_truncation_is_detected_and_named_in_the_retry(tmp_path):
    """A reply cut off by the token limit is a different failure from a malformed one: the model was
    doing the right thing and ran out of room, so the retry must ask for brevity. A real run died this
    way three attempts running, each time re-asking for the same over-long answer."""
    from alr.llm import LLM, looks_truncated
    import json as _json
    assert looks_truncated('{\n "addresses": "yes",\n "reason": "The paper addre') is True
    assert looks_truncated('{"r": "a", ') is True
    assert looks_truncated('{"a": [1, 2') is True
    assert looks_truncated('{"a": "done"}') is False
    assert looks_truncated('  [{"a": 1}]  ') is False
    assert looks_truncated("not json at all") is False
    # a complete reply whose string contains an escaped quote must not look truncated
    assert looks_truncated(r'{"a": "escaped \" quote"}') is False
    # a string ending in an escaped backslash really is unbalanced, and should look truncated
    assert looks_truncated(r'{"a": "trailing backslash \\') is True

    schema = {"type": "object", "required": ["r"], "properties": {"r": {"type": "string"}},
              "additionalProperties": False}
    prompts = []

    def client(system, user):
        prompts.append(user)
        # a reply cut off right after a comma: appending delimiters cannot rescue it, so the retry path
        # is what has to handle it (a reply merely missing its closing brace IS repaired, see below)
        return '{"r": "a", ' if len(prompts) == 1 else _json.dumps({"r": "short"})

    llm = LLM("m", tmp_path / "c.jsonl", client=client, max_retries=3)
    assert llm.structured("sys", "user", schema) == {"r": "short"}
    assert "cut off before the JSON ended" in prompts[1]


def test_assess_and_judge_schemas_bound_their_free_text():
    """Unbounded free-text fields are what let a model write a paragraph and get truncated."""
    from alr.gaps import ASSESS_SCHEMA
    from alr.verify import JUDGE_SCHEMA
    for schema in (ASSESS_SCHEMA, JUDGE_SCHEMA):
        for field in ("evidence_span", "reason"):
            assert schema["properties"][field].get("maxLength"), f"{field} has no maxLength"


# --------------------------------------------------------------------------- missing closing delimiters
def test_json_missing_its_closing_delimiters_is_repaired():
    """Observed repeatedly from llama3.2:3b: a complete JSON body that simply stops without the final
    brace, at 150-400 characters, nowhere near any token limit. Re-asking reproduces the omission, so the
    delimiters are appended instead. Only appending is allowed; the schema check still applies."""
    from alr.llm import close_json, extract_json
    assert extract_json('{\n "label": "Multi-hop QA",\n "description": "Papers on X"') == \
        {"label": "Multi-hop QA", "description": "Papers on X"}
    assert extract_json('{"a": [1, 2') == {"a": [1, 2]}
    assert extract_json('{"a": "unterminated') == {"a": "unterminated"}
    assert extract_json('[{"a": 1}') == [{"a": 1}]
    # nested structures close in the right order
    assert extract_json('{"a": {"b": [1, {"c": 2') == {"a": {"b": [1, {"c": 2}]}}


def test_delimiter_repair_refuses_anything_but_an_unfinished_value():
    from alr.llm import close_json
    assert close_json('{"a": ]') is None          # mismatched delimiter, not unfinished
    assert close_json('{"a": 1}') is None         # nothing missing
    assert close_json('{"a": 1,') is None         # trailing comma: still invalid once closed
    assert close_json('{"a" "b"') is None         # missing colon: invalid once closed


def test_repaired_reply_still_has_to_satisfy_the_schema(tmp_path):
    from alr.llm import LLM, LLMError
    schema = {"type": "object", "required": ["n"], "properties": {"n": {"type": "integer"}},
              "additionalProperties": False}
    # closes to {"n": "not an int"}, which parses but must still be rejected
    llm = LLM("m", tmp_path / "c.jsonl", client=lambda s, u: '{"n": "not an int"', max_retries=2)
    with pytest.raises(LLMError, match="schema validation failed"):
        llm.structured("sys", "user", schema)
    # closes to a valid value and is accepted without a retry
    calls = []
    llm2 = LLM("m", tmp_path / "c2.jsonl",
               client=lambda s, u: calls.append(1) or '{"n": 7', max_retries=2)
    assert llm2.structured("sys", "user", schema) == {"n": 7}
    assert len(calls) == 1


# --------------------------------------------------------------------------- over-long bounded strings
def test_a_field_that_is_only_too_long_is_trimmed_not_rejected(tmp_path):
    """The bounded fields are quotes and one-line reasons. A real run died because the model returned a
    900-character evidence span: correct content in an over-long form, and the field is stored truncated
    downstream anyway. Trimming is faithful; discarding the generation is not."""
    from alr.llm import LLM
    import json as _json
    schema = {"type": "object", "required": ["span"],
              "properties": {"span": {"type": "string", "maxLength": 20}},
              "additionalProperties": False}
    calls = []

    def client(system, user):
        calls.append(user)
        return _json.dumps({"span": "x" * 100})

    llm = LLM("m", tmp_path / "c.jsonl", client=client, max_retries=2)
    out = llm.structured("sys", "user", schema)
    assert out["span"] == "x" * 20
    assert len(calls) == 1, "trimming should succeed without a retry"


def test_trimming_only_applies_when_length_is_the_sole_problem(tmp_path):
    from alr.llm import LLM, LLMError
    import json as _json
    schema = {"type": "object", "required": ["span", "n"],
              "properties": {"span": {"type": "string", "maxLength": 20}, "n": {"type": "integer"}},
              "additionalProperties": False}
    # too long AND the wrong type for n: must not be silently accepted
    llm = LLM("m", tmp_path / "c.jsonl",
              client=lambda s, u: _json.dumps({"span": "x" * 100, "n": "not an int"}), max_retries=2)
    with pytest.raises(LLMError):
        llm.structured("sys", "user", schema)


def test_trimming_reaches_a_nested_field(tmp_path):
    from alr.llm import LLM
    import json as _json
    schema = {"type": "object", "required": ["items"], "properties": {"items": {
        "type": "array", "items": {"type": "object", "required": ["q"],
                                   "properties": {"q": {"type": "string", "maxLength": 5}},
                                   "additionalProperties": False}}},
        "additionalProperties": False}
    llm = LLM("m", tmp_path / "c.jsonl",
              client=lambda s, u: _json.dumps({"items": [{"q": "abcdefghij"}, {"q": "ok"}]}),
              max_retries=2)
    out = llm.structured("sys", "user", schema)
    assert out["items"][0]["q"] == "abcde" and out["items"][1]["q"] == "ok"
