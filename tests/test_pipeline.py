"""End-to-end pipeline behaviour with mocked LLM and mocked APIs. No network, no GPU."""
from __future__ import annotations

import json

import pytest

from alr.gaps import Gap, falsify_gap
from alr.llm import LLM
from alr.pipeline import Settings, parse_single_agent_references, run_pipeline
from alr.trace import Trace
from alr.verify import verify_and_repair
from tests.fakes import FakeEmbedder, FakeSources, fake_llm_client


def build(tmp_path, condition: dict | None = None, client=None):
    trace = Trace(tmp_path / "trace.jsonl")
    llm = LLM("fake", tmp_path / "llm.jsonl", client=client or fake_llm_client(), trace=trace)
    s = Settings(topic="entity graph retrieval for news question answering", out_dir=tmp_path / "out",
                 n_queries=4, limit_per_query=5, top_k_papers=4, max_gaps=2,
                 grounding_backend="llm", use_fulltext=False, max_repair_rounds=1,
                 **(condition or {}))
    return s, llm, FakeEmbedder(), FakeSources(), trace


def test_full_pipeline_writes_every_artifact(tmp_path):
    s, llm, emb, src, trace = build(tmp_path)
    summary = run_pipeline(s, llm, emb, src, trace)
    for name in ("review.md", "references.bib", "comparison_table.csv", "gaps.md", "gaps.json",
                 "coverage_matrix.json", "summary.json", "trace.json",
                 "verification_before.json", "verification_after.json"):
        assert (s.out_dir / name).exists(), f"missing {name}"
    assert summary["mode"] == "multi_agent" and summary["n_papers_read"] >= 1
    review = (s.out_dir / "review.md").read_text()
    assert "Not verified by a human" in review
    # the trace captured every agent
    agents = {st.agent for st in trace.steps}
    assert {"planner", "retriever", "reader", "synthesizer", "gap", "falsifier", "verifier"} <= agents


def test_falsifier_refutes_a_gap_that_a_counter_paper_addresses(tmp_path):
    """The counter-search must surface a paper the retriever never saw and flip the verdict."""
    s, llm, emb, src, trace = build(tmp_path)
    run_pipeline(s, llm, emb, src, trace)
    gaps = json.loads((s.out_dir / "gaps.json").read_text())
    assert gaps and gaps[0]["verdict"] == "refuted"
    assert gaps[0]["n_counter_papers_read"] >= 1
    assert gaps[0]["counter_queries"], "no counter-queries were issued"
    titles = [c["title"] for c in gaps[0]["counter_evidence"] if c["addresses"] == "yes"]
    assert any("Time-aware entity graphs" in t for t in titles)
    md = (s.out_dir / "gaps.md").read_text()
    assert "verdict: refuted" in md and "counter-search queries" in md


def test_without_falsifier_no_verdicts_are_claimed(tmp_path):
    s, llm, emb, src, trace = build(tmp_path, {"use_falsifier": False})
    run_pipeline(s, llm, emb, src, trace)
    gaps = json.loads((s.out_dir / "gaps.json").read_text())
    assert all(g["verdict"] is None for g in gaps)
    md = (s.out_dir / "gaps.md").read_text()
    assert "falsifier agent was disabled" in md
    assert "verdict:" not in md
    assert "falsifier" not in {st.agent for st in trace.steps}


def test_falsify_gap_is_a_no_op_when_nothing_is_found(tmp_path):
    """A gap nothing addresses must come back `supported`, with the search effort recorded."""
    s, llm, emb, src, trace = build(tmp_path)
    gap = Gap(statement="No prior work studies underwater basket weaving for QA.",
              why_it_is_a_gap="Nothing in the corpus mentions it.", evidence_papers=[],
              kind="uncovered_combination")
    out = falsify_gap(llm, FakeSources(counter=[]), gap, s.topic, set(), trace=trace)
    assert out.verdict == "supported" and out.counter_queries
    assert "none addresses the gap" in out.verdict_reason


def test_verifier_catches_a_fabricated_citation(tmp_path):
    s, llm, emb, src, trace = build(tmp_path, client=fake_llm_client(cite_missing=True))
    run_pipeline(s, llm, emb, src, trace)
    before = json.loads((s.out_dir / "verification_before.json").read_text())
    keys = {c["key"]: c for c in before["citations"]}
    assert "nonexistent2030ghost" in keys
    assert keys["nonexistent2030ghost"]["api_verified"] is False
    assert before["citation_existence_rate"] < 1.0


def test_verifier_removes_an_ungrounded_claim_and_improves_the_rate(tmp_path):
    s, llm, emb, src, trace = build(tmp_path, client=fake_llm_client(ungrounded_claim=True))
    run_pipeline(s, llm, emb, src, trace)
    before = json.loads((s.out_dir / "verification_before.json").read_text())
    after = json.loads((s.out_dir / "verification_after.json").read_text())
    assert before["claim_grounding_rate"] < 1.0
    assert after["claim_grounding_rate"] >= before["claim_grounding_rate"]
    assert "0.99" not in (s.out_dir / "review.md").read_text()  # the invented number is gone


def test_no_verifier_ablation_leaves_the_draft_alone(tmp_path):
    s, llm, emb, src, trace = build(tmp_path, {"use_verifier": False},
                                    client=fake_llm_client(ungrounded_claim=True))
    run_pipeline(s, llm, emb, src, trace)
    assert "0.99" in (s.out_dir / "review.md").read_text()      # unrepaired, as the ablation intends
    assert not (s.out_dir / "verification_after.json").exists()


def test_single_agent_baseline_citations_are_checked_against_the_apis(tmp_path):
    s, llm, emb, src, trace = build(tmp_path, {"single_agent": True, "use_verifier": False,
                                               "use_falsifier": False})
    summary = run_pipeline(s, llm, emb, src, trace)
    assert summary["mode"] == "single_agent"
    checks = json.loads((s.out_dir / "citation_checks.json").read_text())
    by_key = {c["key"]: c for c in checks}
    assert by_key["smith2019imaginary"]["api_verified"] is False   # invented paper caught
    assert by_key["lovelace2022entity"]["api_verified"] is True    # real one accepted
    assert 0.0 < summary["citation_existence_rate"] < 1.0


def test_parse_single_agent_references_handles_the_shapes_models_actually_produce():
    """Both formats seen from a real model. Getting this wrong invalidates the baseline's whole point:
    an earlier version took the text after the key as the title, extracted "Chen, Y., et al", and every
    citation failed verification -- which looked like a 100% fabrication rate and was a parser artifact."""
    quoted_authors_first = (
        "Some prose paragraph that starts with a capitalised word and runs on for a while.\n\n"
        "**Reference List**\n\n"
        '[chen2019newsqa] Chen, Y., et al. "NewsQA: A Dataset for News Question Answering." '
        "arXiv preprint arXiv:1904.08265 (2019).\n"
        '[vaswani2017attention] Vaswani, A., et al. "Attention Is All You Need." NeurIPS (2017).\n')
    refs = parse_single_agent_references(quoted_authors_first)
    titles = {r["key"]: r["title"] for r in refs}
    assert titles["chen2019newsqa"].startswith("NewsQA: A Dataset for News Question Answering")
    assert titles["vaswani2017attention"].startswith("Attention Is All You Need")
    assert "Chen" not in titles["chen2019newsqa"], "author names leaked into the title"
    assert len(refs) == 2, f"prose was parsed as a reference: {[r['key'] for r in refs]}"

    numeric_keys = (
        "**References**\n\n"
        '[1] Li, Y., et al. "Attention Pruning for Transformer-Based Summarization." In ACL, 2020.\n'
        '[2] Wang, Y., et al. "Sparse Attention Mechanisms." In NAACL, 2020.\n')
    refs2 = parse_single_agent_references(numeric_keys)
    assert {r["key"] for r in refs2} == {"1", "2"}
    assert refs2[0]["title"].startswith("Attention Pruning")


def test_parse_single_agent_references_handles_common_shapes():
    text = ("## References\n\n"
            "[a2020one] A Real Title Here. J. Doe. ACL, 2020.\n"
            "- b2021two: Another Title (NeurIPS, 2021)\n"
            "1. [c2022three] Third Title Of Things. Someone. 2022.\n"
            "short\n")
    refs = parse_single_agent_references(text)
    keys = {r["key"] for r in refs}
    assert {"a2020one", "b2021two", "c2022three"} <= keys
    assert next(r for r in refs if r["key"] == "a2020one")["title"] == "A Real Title Here"


def test_pipeline_survives_an_unreadable_paper(tmp_path):
    """One paper that cannot be extracted must not abort the run.

    The failure has to persist across every retry, otherwise `LLM.structured` simply succeeds on the
    second attempt and the error path is never exercised.
    """
    base = fake_llm_client()
    doomed = "Dense retrieval baselines for open-domain QA"

    def flaky(system, user):
        if "extract structured information" in system.lower() and doomed in user:
            return "this is not json at all"
        return base(system, user)

    s, llm, emb, src, trace = build(tmp_path, client=flaky)
    summary = run_pipeline(s, llm, emb, src, trace)
    assert summary["n_papers_read"] >= 1
    assert any(st.action == "extract_failed" for st in trace.steps)


def test_duplicate_citation_keys_are_disambiguated(tmp_path):
    from alr.apis import Paper
    dupes = [Paper(title="Graph retrieval for question answering", authors=["Ada Lovelace"], year=2022,
                   venue="ACL", abstract="Graph retrieval on HotpotQA.", doi="10.1/x1"),
             Paper(title="Graph retrieval for question answering again", authors=["Ada Lovelace"],
                   year=2022, venue="ACL", abstract="Graph retrieval on NQ.", doi="10.1/x2")]
    assert dupes[0].citation_key() == dupes[1].citation_key()   # they really do collide
    s, llm, emb, _, trace = build(tmp_path)
    summary = run_pipeline(s, llm, emb, FakeSources(corpus=dupes, counter=[]), trace)
    bib = (s.out_dir / "references.bib").read_text()
    import re
    keys = re.findall(r"@\w+\{([^,]+),", bib)
    assert len(keys) == len(set(keys)) == summary["n_papers_read"]


def test_verify_and_repair_is_idempotent_on_a_clean_draft(tmp_path):
    from alr.agents import PaperRecord
    from tests.fakes import FAKE_CORPUS
    recs = [PaperRecord(FAKE_CORPUS[0], {"problem": "retrieval", "method": "entity graph",
                                         "datasets": ["HotpotQA"], "metrics": ["Hit@10"],
                                         "main_results": ["Hit@10 of 0.81"], "stated_limitations": [],
                                         "task": "multi-hop QA", "language_or_domain": "wikipedia"},
                        "abstract", 100, FAKE_CORPUS[0].citation_key())]
    draft = f"Entity-graph retrieval is studied for multi-hop QA [{recs[0].citation_key}]."
    llm = LLM("fake", tmp_path / "l.jsonl", client=fake_llm_client())
    final, before, after = verify_and_repair(draft, recs, FakeSources(), llm, grounder=None,
                                             max_rounds=2)
    assert before.claim_grounding_rate == 1.0 and after.rounds == 0
    assert final.strip() == draft.strip()


def test_rerunning_a_failed_condition_clears_its_partial_artifacts(tmp_path, monkeypatch):
    """A retry must not append to the previous attempt's trace or leave its stale tables behind.

    Without this the audit trail silently contains two runs' steps interleaved, and a reader cannot tell
    which review a given step produced.
    """
    import run as runner_module
    out = tmp_path / "runs" / "some-topic" / "full"
    out.mkdir(parents=True)
    (out / "trace.jsonl").write_text('{"step_id": "old-0000", "agent": "planner"}\n')
    (out / "comparison_table.csv").write_text("stale,data\n1,2\n")
    assert not (out / "summary.json").exists()

    calls = {}

    def fake_run_pipeline(settings, llm, embedder, sources, trace):
        calls["trace_lines"] = (settings.out_dir / "trace.jsonl").read_text().splitlines() \
            if (settings.out_dir / "trace.jsonl").exists() else []
        calls["stale_present"] = (settings.out_dir / "comparison_table.csv").exists()
        (settings.out_dir / "summary.json").write_text("{}")
        return {"mode": "multi_agent"}

    monkeypatch.setattr(runner_module, "run_pipeline", fake_run_pipeline)
    monkeypatch.setattr(runner_module, "make_components",
                        lambda cfg, trace, smoke: (None, None, None))
    cfg = {"cache_dir": str(tmp_path / "cache"),
           "pipeline": {"n_queries": 2, "limit_per_query": 2, "top_k_papers": 2, "max_gaps": 1,
                        "grounding_backend": "llm", "use_fulltext": False, "check_apis": False,
                        "max_repair_rounds": 1, "top_venue_only": False, "nli_threshold": 0.5,
                        "nli_model": "x", "seed": 13}}
    runner_module.stage_run(cfg, ["some topic"], ["full"], tmp_path / "runs", smoke=False)
    assert calls["stale_present"] is False, "a stale table from the failed attempt survived"
    assert not any("old-0000" in l for l in calls["trace_lines"]), "the old trace was appended to"
