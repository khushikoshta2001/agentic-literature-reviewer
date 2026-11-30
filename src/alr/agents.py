"""The planner, retriever-ranker, per-paper reader and synthesizer agents.

Each agent that produces structured output declares a JSON schema and goes through `LLM.structured`, so a
malformed reply is retried with the validation error fed back and, if it still fails, recorded as a failure
in the trace instead of silently becoming part of the review.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

import numpy as np

from .apis import Paper, Sources, dedupe

# --------------------------------------------------------------------------- planner

PLANNER_SYSTEM = ("You plan literature reviews. You decompose a topic into the sub-questions a review must "
                  "answer, and the search queries that would find the relevant papers. You never cite or "
                  "invent papers: you only produce questions and queries.")

PLAN_SCHEMA = {
    "type": "object",
    "required": ["sub_questions", "queries"],
    "properties": {
        "sub_questions": {"type": "array", "minItems": 3, "maxItems": 10,
                          "items": {"type": "string", "minLength": 10}},
        "queries": {"type": "array", "minItems": 4, "maxItems": 16,
                    "items": {"type": "string", "minLength": 3}},
    },
    "additionalProperties": False,
}


def plan(llm, topic: str, n_queries: int = 10) -> dict:
    user = (f"Topic: {topic}\n\n"
            f"Produce the sub-questions a literature review of this topic must answer, and about "
            f"{n_queries} search queries to find the relevant papers. Queries should be keyword-style "
            f"(not natural-language questions), should cover the main methods, datasets, metrics and "
            f"competing approaches, and should differ from one another.")
    return llm.structured(PLANNER_SYSTEM, user, PLAN_SCHEMA, agent="planner", action="plan")


# --------------------------------------------------------------------------- retriever / ranker

TOP_VENUE_PATTERNS = [
    r"\bACL\b", r"\bEMNLP\b", r"\bNAACL\b", r"\bEACL\b", r"\bCOLING\b", r"\bTACL\b",
    r"Transactions of the Association for Computational Linguistics",
    r"\bNeurIPS\b", r"Neural Information Processing Systems", r"\bICML\b", r"\bICLR\b", r"\bAAAI\b",
    r"\bIJCAI\b", r"\bSIGIR\b", r"\bKDD\b", r"\bWWW\b", r"\bWSDM\b", r"\bCIKM\b", r"\bCVPR\b",
    r"\bICCV\b", r"\bECCV\b", r"\bJMLR\b", r"Journal of Machine Learning Research", r"\bNature\b",
    r"\bScience\b", r"\bPNAS\b",
]
_TOP_VENUE = re.compile("|".join(TOP_VENUE_PATTERNS), re.I)


def is_top_venue(venue: str | None) -> bool:
    return bool(venue and _TOP_VENUE.search(venue))


@dataclass
class Ranked:
    paper: Paper
    relevance: float
    score: float
    reasons: dict = field(default_factory=dict)


def retrieve_and_rank(sources: Sources, queries: list[str], topic: str, embedder, limit_per_query: int = 20,
                      top_k: int = 40, top_venue_only: bool = False, trace=None) -> list[Ranked]:
    """Search every query, deduplicate, then rank by embedding relevance plus venue and citation signals.

    The ranking is deliberately simple and explicit so it can be reported: relevance is cosine similarity
    between the topic and the paper's title+abstract; a top-venue paper gets a fixed bonus; citations enter
    as a log-scaled term. No LLM judges relevance here.
    """
    found: list[Paper] = []
    for q in queries:
        found += sources.search(q, limit_per_query)
    papers = dedupe(found)
    if top_venue_only:
        papers = [p for p in papers if is_top_venue(p.venue)]
    if not papers:
        return []

    texts = [f"{p.title}. {p.abstract or ''}"[:2000] for p in papers]
    emb = embedder.encode([topic] + texts, normalize_embeddings=True, show_progress_bar=False)
    emb = np.asarray(emb, dtype=np.float32)
    rel = emb[1:] @ emb[0]

    ranked = []
    for p, r in zip(papers, rel):
        cites = np.log1p(p.citation_count or 0) / 10.0
        venue_bonus = 0.15 if is_top_venue(p.venue) else 0.0
        ranked.append(Ranked(paper=p, relevance=float(r), score=float(r + venue_bonus + 0.05 * cites),
                             reasons={"relevance": round(float(r), 4), "top_venue": venue_bonus > 0,
                                      "citation_count": p.citation_count}))
    ranked.sort(key=lambda x: -x.score)
    if trace:
        trace.record("retriever", "rank",
                     {"n_queries": len(queries), "top_venue_only": top_venue_only},
                     {"n_found": len(found), "n_deduped": len(papers), "n_kept": min(top_k, len(ranked)),
                      "n_top_venue": sum(1 for r in ranked if r.reasons["top_venue"])})
    return ranked[:top_k]


# --------------------------------------------------------------------------- reader (per-paper extraction)

READER_SYSTEM = ("You extract structured information from a single research paper. You use only the text "
                 "given to you. If the text does not state something, use null or an empty list: never "
                 "guess, and never use knowledge from outside the provided text.")

EXTRACTION_SCHEMA = {
    "type": "object",
    "required": ["problem", "method", "datasets", "metrics", "main_results", "stated_limitations",
                 "language_or_domain", "task"],
    "properties": {
        "problem": {"type": ["string", "null"]},
        "task": {"type": ["string", "null"]},
        "method": {"type": ["string", "null"]},
        "method_family": {"type": ["string", "null"]},
        "datasets": {"type": "array", "items": {"type": "string"}},
        "metrics": {"type": "array", "items": {"type": "string"}},
        "main_results": {"type": "array", "items": {"type": "string"}},
        "stated_limitations": {"type": "array", "items": {"type": "string"}},
        "language_or_domain": {"type": ["string", "null"]},
    },
    "additionalProperties": False,
}


@dataclass
class PaperRecord:
    paper: Paper
    extraction: dict
    text_source: str          # "arxiv_html" | "abstract" | "none"
    text_chars: int
    citation_key: str


def read_paper(llm, paper: Paper, sources: Sources, use_fulltext: bool = True,
               max_chars: int = 24000, trace=None) -> PaperRecord:
    """Extract the schema from a paper, recording which text source was used.

    A paper with no retrievable text yields an empty extraction. That must be visible: an empty record
    contributes nothing to the coverage matrix, so silently dropping it would bias the gap analysis
    towards "nobody studied X" whenever X's papers merely had no abstract available.
    """
    text, source = None, "none"
    if use_fulltext and paper.arxiv_id and "arxiv" in sources.clients:
        text, source = sources.clients["arxiv"].fulltext(paper.arxiv_id)
    if not text:
        text, source = (paper.abstract, "abstract") if paper.abstract else (None, "none")
    body = (text or "")[:max_chars]
    if not body:
        extraction = {k: ([] if EXTRACTION_SCHEMA["properties"][k]["type"] == "array" else None)
                      for k in EXTRACTION_SCHEMA["required"]}
        if trace:
            trace.record("reader", "no_text", {"title": paper.title, "source": paper.source},
                         {"skipped": True}, error="no abstract or full text available")
        return PaperRecord(paper, extraction, "none", 0, paper.citation_key())

    user = (f"Paper title: {paper.title}\n"
            f"Venue: {paper.venue or 'unknown'}  Year: {paper.year or 'unknown'}\n"
            f"Text source: {source}\n\n{body}\n\n"
            "Extract the fields. `main_results` should be short factual statements including numbers where "
            "the text gives them. `stated_limitations` must be limitations the authors themselves state.")
    extraction = llm.structured(READER_SYSTEM, user, EXTRACTION_SCHEMA, agent="reader",
                                action=f"extract:{paper.citation_key()}")
    return PaperRecord(paper, extraction, source, len(body), paper.citation_key())


# --------------------------------------------------------------------------- synthesizer

TAXONOMY_SYSTEM = ("You name and describe clusters of research papers. You are given the titles and methods "
                   "of papers that an embedding model grouped together; you give the group a short label "
                   "and one sentence describing what its papers have in common. You never invent papers.")

TAXONOMY_SCHEMA = {
    "type": "object",
    "required": ["label", "description"],
    "properties": {"label": {"type": "string", "minLength": 3, "maxLength": 80},
                   "description": {"type": "string", "minLength": 10}},
    "additionalProperties": False,
}


def cluster_papers(records: list[PaperRecord], embedder, n_clusters: int | None = None,
                   seed: int = 13) -> dict[int, list[int]]:
    """Embedding-based clustering of papers (k-means on title+method+problem)."""
    from sklearn.cluster import KMeans
    if len(records) < 3:
        return {0: list(range(len(records)))}
    texts = [f"{r.paper.title}. {r.extraction.get('problem') or ''} {r.extraction.get('method') or ''}"[:1500]
             for r in records]
    emb = np.asarray(embedder.encode(texts, normalize_embeddings=True, show_progress_bar=False),
                     dtype=np.float32)
    k = n_clusters or max(2, min(8, round(len(records) ** 0.5)))
    labels = KMeans(n_clusters=k, random_state=seed, n_init=10).fit_predict(emb)
    out: dict[int, list[int]] = {}
    for i, c in enumerate(labels):
        out.setdefault(int(c), []).append(i)
    return out


def label_cluster(llm, records: list[PaperRecord], idxs: list[int]) -> dict:
    listing = "\n".join(
        f"- {records[i].paper.title} | method: {records[i].extraction.get('method') or 'unknown'}"
        for i in idxs[:12])
    return llm.structured(TAXONOMY_SYSTEM, f"Papers in this group:\n{listing}", TAXONOMY_SCHEMA,
                          agent="synthesizer", action="label_cluster")


def comparison_rows(records: list[PaperRecord]) -> list[dict]:
    """The cross-paper comparison table, built from extractions only (no model involved)."""
    rows = []
    for r in records:
        e = r.extraction
        rows.append({
            "citation_key": r.citation_key,
            "title": r.paper.title,
            "year": r.paper.year,
            "venue": r.paper.venue,
            "top_venue": is_top_venue(r.paper.venue),
            "task": e.get("task"),
            "method": e.get("method"),
            "method_family": e.get("method_family"),
            "datasets": "; ".join(e.get("datasets") or []),
            "metrics": "; ".join(e.get("metrics") or []),
            "language_or_domain": e.get("language_or_domain"),
            "n_stated_limitations": len(e.get("stated_limitations") or []),
            "text_source": r.text_source,
            "doi": r.paper.doi,
            "arxiv_id": r.paper.arxiv_id,
            "url": r.paper.url,
        })
    return rows


REVIEW_SYSTEM = ("You write literature reviews. Every factual sentence must be supported by the provided "
                 "paper summaries and must carry an inline citation key in square brackets, e.g. "
                 "[smith2020method]. You may only use the citation keys given to you. You never cite a "
                 "paper that is not listed, and you never state a result that the summaries do not contain. "
                 "If the evidence is thin, say so explicitly.")


def draft_review(llm, topic: str, clusters: dict[int, dict], records: list[PaperRecord],
                 sub_questions: list[str]) -> str:
    """Draft the review in Markdown with inline citation keys."""
    by_key = {r.citation_key: r for r in records}
    blocks = []
    for cid, info in clusters.items():
        lines = [f"### Group: {info['label']}", info["description"]]
        for i in info["members"]:
            r = records[i]
            e = r.extraction
            lines.append(
                f"- [{r.citation_key}] {r.paper.title} ({r.paper.venue or 'no venue'}, {r.paper.year}). "
                f"problem: {e.get('problem')}. method: {e.get('method')}. "
                f"datasets: {', '.join(e.get('datasets') or []) or 'none stated'}. "
                f"results: {' | '.join((e.get('main_results') or [])[:3]) or 'none stated'}. "
                f"limitations: {' | '.join((e.get('stated_limitations') or [])[:2]) or 'none stated'}")
        blocks.append("\n".join(lines))
    user = (f"Topic: {topic}\n\nSub-questions the review must answer:\n"
            + "\n".join(f"- {q}" for q in sub_questions)
            + "\n\nAvailable citation keys: " + ", ".join(sorted(by_key)) + "\n\n"
            + "Paper summaries, grouped:\n\n" + "\n\n".join(blocks)
            + "\n\nWrite a Markdown literature review with: an opening paragraph stating what the body of "
              "work covers; one section per group; a section comparing the approaches; and a short section "
              "on what the papers do not cover. Cite with the keys above in square brackets. Do not include "
              "a reference list (it is generated separately).")
    return llm.complete(REVIEW_SYSTEM, user, agent="synthesizer", action="draft_review")


def references_bib(records: list[PaperRecord]) -> str:
    """BibTeX for the retrieved papers. Only API-returned metadata is used."""
    out = []
    for r in sorted(records, key=lambda x: x.citation_key):
        p = r.paper
        kind = "article" if (p.venue and not p.arxiv_id) else ("inproceedings" if p.venue else "misc")
        fields = {"title": "{" + (p.title or "") + "}", "author": " and ".join(p.authors) or "Unknown",
                  "year": p.year or ""}
        if p.venue:
            fields["booktitle" if kind == "inproceedings" else "journal"] = p.venue
        elif p.arxiv_id:
            fields["howpublished"] = f"arXiv preprint arXiv:{p.arxiv_id.split('v')[0]}"
            fields["note"] = "Preprint"
        if p.doi:
            fields["doi"] = p.doi
        if p.arxiv_id:
            fields["eprint"] = p.arxiv_id.split("v")[0]
            fields["archiveprefix"] = "arXiv"
        if p.url:
            fields["url"] = p.url
        body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields.items() if v != "")
        out.append(f"@{kind}{{{r.citation_key},\n{body}\n}}")
    return "\n\n".join(out) + "\n"


def extract_citation_keys(text: str) -> list[str]:
    """Citation keys used in the draft, in order of first appearance."""
    keys: list[str] = []
    for m in re.finditer(r"\[([A-Za-z0-9_;, \-]+)\]", text):
        for part in m.group(1).split(";"):
            for k in part.split(","):
                k = k.strip()
                if k and re.fullmatch(r"[A-Za-z][A-Za-z0-9_\-]{3,}", k) and k not in keys:
                    keys.append(k)
    return keys
