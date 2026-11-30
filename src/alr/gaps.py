"""The gap agent and the falsifier agent.

The gap agent builds a coverage matrix over the attributes extracted from each paper
(task x method family x dataset x language/domain), aggregates the limitations the authors themselves
stated, and proposes candidate gaps with the papers that support each one.

The falsifier agent is the part this project is actually about. For each candidate gap it:

  1. writes search queries *designed to find papers that already address the gap* — the opposite of the
     queries that produced the candidate;
  2. runs those queries against the external APIs, which may return papers the retriever never saw;
  3. reads each promising hit and asks whether it addresses the gap, fully or partly;
  4. assigns a verdict: **supported** (nothing found that addresses it), **partially addressed**
     (something related exists but leaves part of the gap open), or **refuted** (a paper does what the gap
     says is missing), listing the evidence.

The verdicts are what the system reports; the falsifier is also the thing the ablation switches off, so the
evaluation can measure what it changes.
"""
from __future__ import annotations

import itertools
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .agents import PaperRecord
from .apis import Paper, Sources, dedupe

VERDICTS = ("supported", "partially addressed", "refuted")


# --------------------------------------------------------------------------- coverage matrix

def _norm(value: str | None) -> str:
    return (value or "unspecified").strip().lower()[:60] or "unspecified"


def coverage_matrix(records: list[PaperRecord], axes: tuple[str, ...] = ("task", "method_family", "datasets",
                                                                         "language_or_domain")) -> dict:
    """Count papers per combination of attribute values, and per value on each axis.

    `datasets` is a list in the extraction schema, so a paper contributes one cell per dataset it uses.
    Cells with a count of zero are the candidate "not studied" combinations; the gap agent only proposes a
    gap for a combination whose individual values are each well attested, so that an empty cell means
    "nobody combined these" rather than "nobody works on this at all".
    """
    per_axis: dict[str, Counter] = {a: Counter() for a in axes}
    cells: Counter = Counter()
    for r in records:
        e = r.extraction
        values = []
        for a in axes:
            v = e.get(a)
            values.append([_norm(x) for x in v] if isinstance(v, list) and v
                          else ([_norm(v)] if not isinstance(v, list) else ["unspecified"]))
        for combo in itertools.product(*values):
            cells[combo] += 1
            for a, val in zip(axes, combo):
                per_axis[a][val] += 1
    return {"axes": list(axes), "per_axis": {a: dict(c) for a, c in per_axis.items()},
            "cells": {" || ".join(k): v for k, v in cells.items()},
            "n_papers": len(records)}


def empty_combinations(cov: dict, min_axis_count: int = 2, max_out: int = 40) -> list[dict]:
    """Attribute combinations that no paper covers, where each value is attested at least `min_axis_count` times."""
    axes = cov["axes"]
    attested = {a: [v for v, c in cov["per_axis"][a].items()
                    if c >= min_axis_count and v != "unspecified"] for a in axes}
    seen = set(cov["cells"])
    out = []
    for combo in itertools.product(*[attested[a] for a in axes]):
        key = " || ".join(combo)
        if key not in seen:
            support = min(cov["per_axis"][a][v] for a, v in zip(axes, combo))
            out.append({"combination": dict(zip(axes, combo)), "min_axis_support": support})
    out.sort(key=lambda d: -d["min_axis_support"])
    return out[:max_out]


def aggregate_limitations(records: list[PaperRecord]) -> list[dict]:
    """Stated limitations grouped by the papers that state them, most common first."""
    by_text: dict[str, list[str]] = defaultdict(list)
    for r in records:
        for lim in (r.extraction.get("stated_limitations") or []):
            by_text[lim.strip()].append(r.citation_key)
    return sorted(({"limitation": k, "papers": v} for k, v in by_text.items()),
                  key=lambda d: -len(d["papers"]))


# --------------------------------------------------------------------------- gap agent

GAP_SYSTEM = ("You propose research gaps from evidence about a body of papers. A gap must be specific, "
              "checkable, and grounded in the evidence you are given: the papers that support it must be "
              "named by their citation keys. You never claim something is unstudied unless the evidence "
              "shows it. You never invent papers or results.")

GAP_SCHEMA = {
    "type": "object",
    "required": ["gaps"],
    "properties": {"gaps": {"type": "array", "minItems": 1, "maxItems": 12, "items": {
        "type": "object",
        "required": ["statement", "why_it_is_a_gap", "evidence_papers", "kind"],
        "properties": {
            "statement": {"type": "string", "minLength": 20},
            "why_it_is_a_gap": {"type": "string", "minLength": 20},
            "evidence_papers": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "kind": {"type": "string", "enum": ["uncovered_combination", "stated_limitation",
                                                "conflicting_results", "narrow_evaluation"]},
        },
        "additionalProperties": False}}},
    "additionalProperties": False,
}


@dataclass
class Gap:
    statement: str
    why_it_is_a_gap: str
    evidence_papers: list[str]
    kind: str
    verdict: str | None = None
    verdict_reason: str = ""
    counter_queries: list[str] = field(default_factory=list)
    counter_evidence: list[dict] = field(default_factory=list)
    n_counter_papers_read: int = 0

    def to_dict(self) -> dict:
        return {"statement": self.statement, "why_it_is_a_gap": self.why_it_is_a_gap,
                "evidence_papers": self.evidence_papers, "kind": self.kind, "verdict": self.verdict,
                "verdict_reason": self.verdict_reason, "counter_queries": self.counter_queries,
                "counter_evidence": self.counter_evidence,
                "n_counter_papers_read": self.n_counter_papers_read}


def propose_gaps(llm, topic: str, records: list[PaperRecord], cov: dict, max_gaps: int = 8) -> list[Gap]:
    empties = empty_combinations(cov)
    lims = aggregate_limitations(records)
    axis_summary = {a: dict(sorted(vals.items(), key=lambda kv: -kv[1])[:12])
                    for a, vals in cov["per_axis"].items()}
    user = (f"Topic: {topic}\n\n"
            f"{cov['n_papers']} papers were read. Attribute values and how many papers use each:\n"
            f"{axis_summary}\n\n"
            f"Attribute combinations that no paper covers, although each value is used by several papers:\n"
            + "\n".join(f"- {e['combination']} (each value attested >= {e['min_axis_support']} times)"
                        for e in empties[:15])
            + "\n\nLimitations the authors themselves stated, with the papers stating them:\n"
            + "\n".join(f"- {l['limitation']} [{', '.join(l['papers'][:5])}]" for l in lims[:15])
            + f"\n\nPropose at most {max_gaps} research gaps. Ground each one in the evidence above and "
              "name the supporting papers by citation key. Prefer gaps that a single feasible study could "
              "address.")
    value = llm.structured(GAP_SYSTEM, user, GAP_SCHEMA, agent="gap", action="propose")
    gaps = [Gap(**g) for g in value["gaps"][:max_gaps]]
    # keep only citation keys that really exist among the read papers
    known = {r.citation_key for r in records}
    for g in gaps:
        g.evidence_papers = [k for k in g.evidence_papers if k in known]
    return gaps


# --------------------------------------------------------------------------- falsifier

COUNTER_QUERY_SYSTEM = ("You design searches that try to REFUTE a claim that something has not been studied. "
                        "Given a claimed research gap, you write keyword search queries whose hits, if they "
                        "exist, would show the gap is already addressed. You write queries, never papers.")

COUNTER_QUERY_SCHEMA = {
    "type": "object",
    "required": ["queries"],
    "properties": {"queries": {"type": "array", "minItems": 2, "maxItems": 8,
                               "items": {"type": "string", "minLength": 3}}},
    "additionalProperties": False,
}

ASSESS_SYSTEM = ("You judge whether a specific paper addresses a claimed research gap. You use only the "
                 "provided text about the paper. You answer 'yes' only if the paper does the thing the gap "
                 "says is missing, 'partly' if it addresses some of it, and 'no' otherwise. You quote the "
                 "span of the provided text that justifies your answer; if there is no such span, answer "
                 "'no'.")

# The free-text fields carry maxLength so the schema itself asks for brevity: without a bound a model will
# write a paragraph and the reply gets cut off mid-JSON by the token limit, wasting the whole generation.
ASSESS_SCHEMA = {
    "type": "object",
    "required": ["addresses", "evidence_span", "reason"],
    "properties": {
        "addresses": {"type": "string", "enum": ["yes", "partly", "no"]},
        "evidence_span": {"type": ["string", "null"], "maxLength": 400},
        "reason": {"type": "string", "minLength": 5, "maxLength": 400},
    },
    "additionalProperties": False,
}


def falsify_gap(llm, sources: Sources, gap: Gap, topic: str, known_keys: set[str],
                max_queries: int = 5, max_papers: int = 6, trace=None) -> Gap:
    """Search for counter-evidence to one gap and assign a verdict."""
    q = llm.structured(COUNTER_QUERY_SYSTEM,
                       f"Topic area: {topic}\n\nClaimed gap: {gap.statement}\n\n"
                       f"Why it is claimed to be a gap: {gap.why_it_is_a_gap}\n\n"
                       f"Write search queries that would find papers already doing this.",
                       COUNTER_QUERY_SCHEMA, agent="falsifier", action="counter_queries")
    gap.counter_queries = q["queries"][:max_queries]

    hits: list[Paper] = []
    for query in gap.counter_queries:
        hits += sources.search(query, limit=10)
    candidates = [p for p in dedupe(hits) if p.citation_key() not in known_keys and (p.abstract or p.arxiv_id)]
    candidates = candidates[:max_papers]

    assessments = []
    for p in candidates:
        text = p.abstract or ""
        if not text and p.arxiv_id and "arxiv" in sources.clients:
            text = (sources.clients["arxiv"].fulltext(p.arxiv_id)[0] or "")[:8000]
        if not text:
            continue
        a = llm.structured(
            ASSESS_SYSTEM,
            f"Claimed gap: {gap.statement}\n\nPaper: {p.title} ({p.venue or 'no venue'}, {p.year})\n\n"
            f"Text about the paper:\n{text[:8000]}\n\n"
            "Keep `reason` and `evidence_span` under 300 characters each.",
            ASSESS_SCHEMA, agent="falsifier", action="assess")
        assessments.append({"title": p.title, "venue": p.venue, "year": p.year, "doi": p.doi,
                            "arxiv_id": p.arxiv_id, "url": p.url, "addresses": a["addresses"],
                            "evidence_span": (a.get("evidence_span") or "")[:500], "reason": a["reason"]})
    gap.n_counter_papers_read = len(assessments)
    gap.counter_evidence = assessments

    yes = [a for a in assessments if a["addresses"] == "yes"]
    partly = [a for a in assessments if a["addresses"] == "partly"]
    if yes:
        gap.verdict = "refuted"
        gap.verdict_reason = (f"{len(yes)} paper(s) found by targeted counter-search appear to do this, "
                              f"e.g. \"{yes[0]['title']}\"")
    elif partly:
        gap.verdict = "partially addressed"
        gap.verdict_reason = (f"{len(partly)} paper(s) address part of it, "
                              f"e.g. \"{partly[0]['title']}\"")
    else:
        gap.verdict = "supported"
        gap.verdict_reason = (f"{len(gap.counter_queries)} targeted counter-searches read "
                              f"{len(assessments)} new paper(s); none addresses the gap")
    if trace:
        trace.record("falsifier", "verdict", {"gap": gap.statement},
                     {"verdict": gap.verdict, "n_queries": len(gap.counter_queries),
                      "n_papers_read": len(assessments),
                      "n_yes": len(yes), "n_partly": len(partly)})
    return gap


def gaps_markdown(gaps: list[Gap], falsifier_used: bool) -> str:
    lines = ["# Candidate research gaps\n"]
    lines.append("Machine-generated and **not verified by a human**. Each gap carries the papers it was "
                 "derived from.\n")
    if falsifier_used:
        counts = Counter(g.verdict for g in gaps)
        lines.append(f"The falsifier agent ran targeted counter-evidence searches for every gap. "
                     f"Verdicts: " + ", ".join(f"{v}: {counts.get(v, 0)}" for v in VERDICTS) + ".\n")
    else:
        lines.append("**The falsifier agent was disabled for this run**, so no gap has been checked against "
                     "counter-evidence and no verdict is given. This is the ablation condition.\n")
    for i, g in enumerate(gaps, 1):
        lines.append(f"## Gap {i}: {g.statement}\n")
        lines.append(f"- kind: `{g.kind}`")
        lines.append(f"- why it is a gap: {g.why_it_is_a_gap}")
        lines.append(f"- evidence papers: {', '.join(f'`{k}`' for k in g.evidence_papers) or 'none matched'}")
        if falsifier_used:
            lines.append(f"- **verdict: {g.verdict}** — {g.verdict_reason}")
            lines.append(f"- counter-searches run: {len(g.counter_queries)}; new papers read: "
                         f"{g.n_counter_papers_read}")
            if g.counter_queries:
                lines.append("- counter-search queries: " + "; ".join(f"`{q}`" for q in g.counter_queries))
            for a in g.counter_evidence:
                span = f" Evidence span: \"{a['evidence_span']}\"" if a["evidence_span"] else ""
                lines.append(f"  - [{a['addresses']}] {a['title']} ({a['venue'] or 'no venue'}, "
                             f"{a['year']}). {a['reason']}{span}")
        lines.append("")
    return "\n".join(lines)
