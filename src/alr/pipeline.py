"""Orchestration: topic in, review out, with every step traced.

Ablation switches (`Settings`) are what the evaluation varies:
  use_verifier   (b) citation + grounding verification and the repair loop
  use_falsifier  the counter-evidence search and gap verdicts
  single_agent   one LLM prompt, no tools, no retrieval: the baseline that shows what the tools buy
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from .agents import (PaperRecord, cluster_papers, comparison_rows, draft_review, extract_citation_keys,
                     label_cluster, plan, read_paper, references_bib, retrieve_and_rank)
from .apis import Sources
from .gaps import coverage_matrix, falsify_gap, gaps_markdown, propose_gaps
from .trace import Trace
from .verify import NLIGrounder, VerificationReport, verify_and_repair, verify_citations


@dataclass
class Settings:
    topic: str
    out_dir: Path
    n_queries: int = 10
    limit_per_query: int = 20
    top_k_papers: int = 25
    top_venue_only: bool = False
    use_fulltext: bool = True
    max_gaps: int = 6
    use_verifier: bool = True
    use_falsifier: bool = True
    single_agent: bool = False
    grounding_backend: str = "nli"      # nli | llm
    nli_threshold: float = 0.5
    nli_model: str = "cross-encoder/nli-deberta-v3-base"
    max_repair_rounds: int = 2
    check_apis: bool = True
    seed: int = 13


SINGLE_AGENT_SYSTEM = ("You write literature reviews from your own knowledge. Cite papers inline in square "
                       "brackets using a citation key of the form firstauthorlastnameYEARword, and end with "
                       "a reference list giving title, authors, venue and year for each key.")


def run_single_agent(llm, settings: Settings) -> str:
    """The no-tools baseline: one prompt, no retrieval, no verification.

    This is the condition that shows how often an LLM asked for a cited review simply invents the papers.
    """
    return llm.complete(SINGLE_AGENT_SYSTEM,
                        f"Write a literature review of: {settings.topic}\n\n"
                        f"Cover the main methods, datasets and results, and cite the relevant papers.",
                        agent="single_agent", action="write_review")


def parse_single_agent_references(text: str) -> list[dict]:
    """Pull (key, title) pairs out of a single-agent review's reference list.

    Getting this right decides whether the baseline's citation-existence rate means anything. Models write
    reference lists in several shapes, and the common one puts the AUTHORS first and the title in quotes:

        [chen2019newsqa] Chen, Y., et al. "NewsQA: A Dataset for News Question Answering." arXiv ...

    An earlier version took the text after the key as the title, which extracted "Chen, Y., et al" and then
    "verified" that against the APIs. Every citation failed, which looked like a 100% fabrication rate and
    was in fact a parser artifact. A quoted span is therefore preferred over positional guessing.
    """
    import re
    out: list[dict] = []
    seen = set()
    # If the review has a reference section, only parse that: body paragraphs start with a capitalised
    # word that otherwise looks like a key ("Time-aware graph retrieval ...") and would be parsed as a
    # reference whose "title" is the rest of the sentence.
    m_sec = re.search(r"^\s*\**\s*#*\s*(?:reference|bibliograph|works cited)", text,
                      re.I | re.M)
    body = text[m_sec.start():] if m_sec else text
    for line in body.splitlines():
        line = line.strip().lstrip("-*0123456789. ").strip()
        # Keys come in two shapes in practice: the authorYEARword the prompt asks for, and plain
        # numbers ([1], [2]) that models fall back to. Both must be handled or a whole review's
        # reference list is silently read as containing nothing.
        m = re.match(r"^\[?([A-Za-z0-9][A-Za-z0-9_\-]{0,39})\]?[:.]?\s+(.+)$", line)
        if not m:
            continue
        key, rest = m.group(1), m.group(2)
        if key in seen or len(rest) < 15:
            continue
        has_quoted = bool(re.search(r'[\"\u201c][^\"\u201c\u201d]{12,300}[\"\u201d]', rest))
        # A quoted title is the reliable marker of a reference entry. Without one, require the key to
        # carry a year, which is what separates an entry from a body paragraph's first word.
        if not has_quoted and not re.search(r"(19|20)\d{2}", key):
            continue
        # 1. a quoted title anywhere in the entry (the dominant format)
        quoted = re.findall(r'[\"\u201c]([^\"\u201c\u201d]{12,300})[\"\u201d]', rest)
        title = quoted[0].strip() if quoted else ""
        # 2. otherwise the segment after an "Authors." prefix, if one is recognisable
        if not title:
            after_authors = re.sub(r"^(?:[A-Z][A-Za-z\-\u2019']+,(?:\s+[A-Z]\.)+(?:,?\s+(?:et al\.?|and))?\s*)+",
                                   "", rest).strip(" .")
            candidate = re.split(r"\.\s|\(\d{4}\)|\bIn\b|\barXiv\b", after_authors)[0].strip(" .\"'")
            title = candidate if len(candidate) >= 12 else ""
        # 3. last resort: the leading segment, as before
        if not title:
            title = re.split(r"\.\s|\(\d{4}\)|\bIn\b|\barXiv\b", rest)[0].strip(" .\"'")
        title = re.sub(r"\s+", " ", title)
        if len(title) < 12:
            continue
        seen.add(key)
        out.append({"key": key, "title": title, "line": line[:300]})
    return out


def run_pipeline(settings: Settings, llm, embedder, sources: Sources, trace: Trace) -> dict:
    """The full multi-agent pipeline (or the single-agent baseline). Writes all artefacts to out_dir."""
    out = settings.out_dir
    out.mkdir(parents=True, exist_ok=True)
    summary: dict = {"topic": settings.topic, "settings": {k: (str(v) if isinstance(v, Path) else v)
                                                           for k, v in asdict(settings).items()}}

    # ---------------- single-agent baseline
    if settings.single_agent:
        with trace.span("single_agent", "run", {"topic": settings.topic}):
            review = run_single_agent(llm, settings)
            refs = parse_single_agent_references(review)
            checks = []
            for r in refs:
                ok, match, reason = sources.verify_title(r["title"])
                checks.append({"key": r["key"], "title": r["title"], "api_verified": ok, "reason": reason,
                               "matched_title": match.title if match else None})
            rate = (sum(c["api_verified"] for c in checks) / len(checks)) if checks else None
            (out / "review.md").write_text(
                "> Machine-generated by a single-LLM baseline with no retrieval and no verification. "
                "Unverified by a human.\n\n" + review)
            (out / "citation_checks.json").write_text(json.dumps(checks, indent=1))
            summary.update({"mode": "single_agent", "n_cited": len(checks),
                            "citation_existence_rate": None if rate is None else round(rate, 4)})
        (out / "summary.json").write_text(json.dumps(summary, indent=2))
        trace.write_json(out / "trace.json")
        return summary

    # ---------------- planner
    with trace.span("planner", "plan", {"topic": settings.topic}):
        p = plan(llm, settings.topic, settings.n_queries)
    sub_questions, queries = p["sub_questions"], p["queries"]

    # ---------------- retriever
    with trace.span("retriever", "retrieve", {"n_queries": len(queries)}):
        ranked = retrieve_and_rank(sources, queries, settings.topic, embedder,
                                   limit_per_query=settings.limit_per_query, top_k=settings.top_k_papers,
                                   top_venue_only=settings.top_venue_only, trace=trace)
    if not ranked:
        raise RuntimeError("no papers retrieved: check network access and API rate limits")

    # ---------------- reader
    records: list[PaperRecord] = []
    with trace.span("reader", "extract_all", {"n_papers": len(ranked)}):
        for r in ranked:
            try:
                records.append(read_paper(llm, r.paper, sources, use_fulltext=settings.use_fulltext,
                                         trace=trace))
            except Exception as e:  # one unreadable paper must not kill the run
                trace.record("reader", "extract_failed", {"title": r.paper.title}, {}, error=str(e)[:300])
    if not records:
        raise RuntimeError("no paper could be read")
    # de-duplicate citation keys (two papers can collide on author+year+word)
    seen: dict[str, int] = {}
    for rec in records:
        if rec.citation_key in seen:
            seen[rec.citation_key] += 1
            rec.citation_key = f"{rec.citation_key}{chr(ord('a') + seen[rec.citation_key] - 1)}"
        else:
            seen[rec.citation_key] = 1

    # ---------------- synthesizer
    with trace.span("synthesizer", "synthesize", {"n_records": len(records)}):
        groups = cluster_papers(records, embedder, seed=settings.seed)
        clusters = {}
        for cid, idxs in groups.items():
            info = label_cluster(llm, records, idxs)
            clusters[cid] = {"label": info["label"], "description": info["description"], "members": idxs}
        draft = draft_review(llm, settings.topic, clusters, records, sub_questions)
    pd.DataFrame(comparison_rows(records)).to_csv(out / "comparison_table.csv", index=False)

    # ---------------- gap agent
    with trace.span("gap", "propose", {"n_records": len(records)}):
        cov = coverage_matrix(records)
        (out / "coverage_matrix.json").write_text(json.dumps(cov, indent=1))
        gaps = propose_gaps(llm, settings.topic, records, cov, max_gaps=settings.max_gaps)

    # ---------------- falsifier
    if settings.use_falsifier:
        known = {r.citation_key for r in records} | {r.paper.citation_key() for r in records}
        with trace.span("falsifier", "falsify_all", {"n_gaps": len(gaps)}):
            gaps = [falsify_gap(llm, sources, g, settings.topic, known, trace=trace) for g in gaps]
    (out / "gaps.md").write_text(gaps_markdown(gaps, settings.use_falsifier))
    (out / "gaps.json").write_text(json.dumps([g.to_dict() for g in gaps], indent=1))

    # ---------------- verifier
    header = ("> Machine-generated literature review. **Not verified by a human.** Citation keys resolve to "
              "`references.bib`, which contains only papers returned by the Semantic Scholar, arXiv or "
              "OpenAlex APIs.\n\n")
    if settings.use_verifier:
        grounder = None
        if settings.grounding_backend == "nli":
            with trace.span("verifier", "load_nli", {"model": settings.nli_model}):
                grounder = NLIGrounder(settings.nli_model)
        with trace.span("verifier", "verify", {"backend": settings.grounding_backend}):
            final, before, after = verify_and_repair(
                draft, records, sources, llm, grounder=grounder, check_apis=settings.check_apis,
                max_rounds=settings.max_repair_rounds, nli_threshold=settings.nli_threshold, trace=trace)
        (out / "verification_before.json").write_text(json.dumps(before.to_dict(), indent=1))
        (out / "verification_after.json").write_text(json.dumps(after.to_dict(), indent=1))
        summary["verification"] = {"before": {k: before.to_dict()[k] for k in
                                              ("n_citations", "citation_existence_rate", "n_claims",
                                               "claim_grounding_rate")},
                                   "after": {k: after.to_dict()[k] for k in
                                             ("n_citations", "citation_existence_rate", "n_claims",
                                              "claim_grounding_rate")},
                                   "repair_rounds": after.rounds}
    else:
        # ablation: report the unverified draft's rates without repairing anything
        with trace.span("verifier", "measure_only", {"use_verifier": False}):
            rep = VerificationReport()
            rep.citations = verify_citations(extract_citation_keys(draft), records, sources,
                                             check_apis=settings.check_apis, trace=trace)
            (out / "verification_before.json").write_text(json.dumps(rep.to_dict(), indent=1))
            summary["verification"] = {"before": {"n_citations": len(rep.citations),
                                                  "citation_existence_rate":
                                                      None if not rep.citations
                                                      else round(rep.citation_existence_rate, 4)},
                                       "after": None, "repair_rounds": 0}
        final = draft

    (out / "review.md").write_text(header + final)
    (out / "references.bib").write_text(references_bib(records))
    summary.update({
        "mode": "multi_agent",
        "n_sub_questions": len(sub_questions),
        "n_queries": len(queries),
        "n_papers_ranked": len(ranked),
        "n_papers_read": len(records),
        "text_sources": pd.Series([r.text_source for r in records]).value_counts().to_dict(),
        "n_papers_without_text": sum(1 for r in records if r.text_source == "none"),
        "api_status": sources.status() if hasattr(sources, "status") else None,
        "n_clusters": len(clusters),
        "n_gaps": len(gaps),
        "gap_verdicts": pd.Series([g.verdict for g in gaps]).value_counts().to_dict()
        if settings.use_falsifier else None,
        "trace": trace.summary(),
    })
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    trace.write_json(out / "trace.json")
    return summary
