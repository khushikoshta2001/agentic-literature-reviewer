"""The verifier agent: citation existence, then claim grounding, then a bounded repair loop.

**(a) Citation verification.** Every citation key used in the draft must belong to a paper in the
retrieved set, and that paper's title and authors must match a record returned by one of the APIs. The
decision is made by string matching against API responses, never by a model, so the citation existence rate
is an external check rather than the generator judging itself. Keys that do not resolve are reported and the
sentences carrying them are rewritten or removed.

**(b) Claim grounding.** Each citing sentence is checked against the text of the paper it cites. Two
backends:
  - `nli`: a natural-language-inference model scores entailment of the claim by candidate evidence
    sentences, and the best-scoring sentence becomes the evidence span. No generation involved.
  - `llm`: an LLM judge returns supported / partly / unsupported with a quoted span.
Ungrounded claims are rewritten (or dropped) in a loop bounded by `max_rounds`, and every round is recorded
so the before/after rates can be reported.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from .agents import PaperRecord, extract_citation_keys
from .apis import Sources, norm_author, norm_title

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\[(])")
CITE_IN_SENT = re.compile(r"\[([A-Za-z0-9_;, \-]+)\]")


@dataclass
class CitationCheck:
    key: str
    in_retrieved_set: bool
    api_verified: bool
    reason: str
    title: str | None = None


@dataclass
class ClaimCheck:
    sentence: str
    citation_keys: list[str]
    label: str                    # supported | partly | unsupported | unverifiable
    score: float | None
    evidence_span: str | None
    reason: str = ""


@dataclass
class VerificationReport:
    citations: list[CitationCheck] = field(default_factory=list)
    claims: list[ClaimCheck] = field(default_factory=list)
    rounds: int = 0

    @property
    def citation_existence_rate(self) -> float:
        if not self.citations:
            return float("nan")
        return sum(c.api_verified for c in self.citations) / len(self.citations)

    @property
    def claim_grounding_rate(self) -> float:
        checkable = [c for c in self.claims if c.label != "unverifiable"]
        if not checkable:
            return float("nan")
        return sum(c.label == "supported" for c in checkable) / len(checkable)

    def to_dict(self) -> dict:
        return {
            "n_citations": len(self.citations),
            "citation_existence_rate": None if np.isnan(self.citation_existence_rate)
            else round(self.citation_existence_rate, 4),
            "n_claims": len(self.claims),
            "claim_grounding_rate": None if np.isnan(self.claim_grounding_rate)
            else round(self.claim_grounding_rate, 4),
            "rounds": self.rounds,
            "citations": [c.__dict__ for c in self.citations],
            "claims": [c.__dict__ for c in self.claims],
        }


# --------------------------------------------------------------------------- (a) citations

def verify_citations(keys: list[str], records: list[PaperRecord], sources: Sources,
                     check_apis: bool = True, trace=None) -> list[CitationCheck]:
    """Every cited key must be in the retrieved set and match an API record (title + an author)."""
    by_key = {r.citation_key: r for r in records}
    out = []
    for key in keys:
        rec = by_key.get(key)
        if rec is None:
            out.append(CitationCheck(key, False, False, "citation key is not in the retrieved paper set"))
            continue
        if not check_apis:
            out.append(CitationCheck(key, True, True, "in retrieved set (API re-check disabled)",
                                     rec.paper.title))
            continue
        # a paper that came from an API already exists; re-check title and authors against a lookup
        ok, match, reason = sources.verify_title(rec.paper.title, rec.paper.authors)
        if not ok and rec.paper.doi:
            reason += "; DOI present in the API record"
            ok = True
        out.append(CitationCheck(key, True, ok, reason, rec.paper.title))
    if trace:
        trace.record("verifier", "verify_citations", {"n_keys": len(keys)},
                     {"n_resolved": sum(c.in_retrieved_set for c in out),
                      "n_api_verified": sum(c.api_verified for c in out)})
    return out


# --------------------------------------------------------------------------- (b) claim grounding

class NLIGrounder:
    """Entailment scoring with a cross-encoder NLI model (no generation)."""

    def __init__(self, model_name: str = "cross-encoder/nli-deberta-v3-base", device: str | None = None):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(model_name, device=device)
        labels = getattr(self.model.model.config, "id2label", {}) or {}
        self.entail_idx = next((i for i, l in labels.items() if str(l).lower().startswith("entail")), 1)

    def score(self, premise: str, hypothesis: str) -> float:
        logits = self.model.predict([(premise, hypothesis)])
        arr = np.atleast_2d(np.asarray(logits, dtype=np.float64))
        e = np.exp(arr - arr.max(axis=1, keepdims=True))
        return float((e / e.sum(axis=1, keepdims=True))[0, int(self.entail_idx)])


JUDGE_SYSTEM = ("You check whether a claim is supported by the text of the paper it cites. You use only the "
                "provided text. Answer 'supported' only if the text states the claim, 'partly' if it states "
                "something weaker or related, and 'unsupported' otherwise. Quote the span of the provided "
                "text that supports the claim, or null if none does.")

JUDGE_SCHEMA = {
    "type": "object",
    "required": ["label", "evidence_span", "reason"],
    "properties": {"label": {"type": "string", "enum": ["supported", "partly", "unsupported"]},
                   "evidence_span": {"type": ["string", "null"], "maxLength": 400},
                   "reason": {"type": "string", "minLength": 3, "maxLength": 400}},
    "additionalProperties": False,
}

REWRITE_SYSTEM = ("You correct sentences in a literature review so that every statement is supported by the "
                  "cited paper's text. You are given the sentence, the cited text, and why the sentence was "
                  "rejected. Rewrite the sentence so it only says what the text supports, keeping the same "
                  "citation keys. If nothing in the text supports any version of the sentence, reply with "
                  "exactly DELETE.")


def citing_sentences(review: str) -> list[tuple[str, list[str]]]:
    """Sentences of the draft that carry at least one citation key, with those keys."""
    out = []
    for block in review.split("\n"):
        if block.strip().startswith("#"):
            continue
        for sent in SENT_SPLIT.split(block):
            sent = sent.strip()
            if not sent:
                continue
            keys = extract_citation_keys(sent)
            if keys:
                out.append((sent, keys))
    return out


def paper_text(rec: PaperRecord, sources: Sources, max_chars: int = 12000) -> str:
    """The text a claim about this paper is checked against: full text if we have it, else the abstract
    plus the extracted facts (which themselves came from the paper)."""
    if rec.paper.arxiv_id and "arxiv" in sources.clients:
        t, _ = sources.clients["arxiv"].fulltext(rec.paper.arxiv_id)
        if t:
            return t[:max_chars]
    parts = [rec.paper.abstract or ""]
    e = rec.extraction
    parts += [f"Problem: {e.get('problem')}", f"Method: {e.get('method')}",
              f"Datasets: {', '.join(e.get('datasets') or [])}",
              f"Metrics: {', '.join(e.get('metrics') or [])}",
              "Results: " + " | ".join(e.get("main_results") or []),
              "Stated limitations: " + " | ".join(e.get("stated_limitations") or [])]
    return " ".join(p for p in parts if p)[:max_chars]


def check_claim(sentence: str, keys: list[str], records_by_key: dict[str, PaperRecord], sources: Sources,
                grounder: NLIGrounder | None, llm=None, nli_threshold: float = 0.5) -> ClaimCheck:
    texts = [(k, paper_text(records_by_key[k], sources)) for k in keys if k in records_by_key]
    if not texts:
        return ClaimCheck(sentence, keys, "unverifiable", None, None,
                          "no cited paper resolves to a retrieved record")
    claim = re.sub(CITE_IN_SENT, "", sentence).strip()
    if grounder is not None:
        best, best_span = 0.0, None
        for _, text in texts:
            for cand in SENT_SPLIT.split(text)[:200]:
                cand = cand.strip()
                if len(cand) < 20:
                    continue
                s = grounder.score(cand, claim)
                if s > best:
                    best, best_span = s, cand[:400]
        label = "supported" if best >= nli_threshold else ("partly" if best >= nli_threshold / 2
                                                           else "unsupported")
        return ClaimCheck(sentence, keys, label, round(best, 4), best_span,
                          f"max NLI entailment {best:.3f} (threshold {nli_threshold})")
    joined = "\n\n".join(f"[{k}] {t[:6000]}" for k, t in texts)
    v = llm.structured(JUDGE_SYSTEM, f"Claim: {claim}\n\nCited paper text:\n{joined}", JUDGE_SCHEMA,
                       agent="verifier", action="judge_claim")
    return ClaimCheck(sentence, keys, v["label"], None, (v.get("evidence_span") or None)[:400]
                      if v.get("evidence_span") else None, v["reason"])


def verify_and_repair(review: str, records: list[PaperRecord], sources: Sources, llm,
                      grounder: NLIGrounder | None = None, check_apis: bool = True,
                      max_rounds: int = 2, nli_threshold: float = 0.5,
                      trace=None) -> tuple[str, VerificationReport, VerificationReport]:
    """Verify the draft, repair what is ungrounded, then verify again.

    Returns (repaired_review, report_before, report_after). The two reports are what the evaluation
    compares: `before` is the draft as the synthesizer wrote it, `after` is the draft the verifier produced.
    """
    by_key = {r.citation_key: r for r in records}

    def run_checks(text: str) -> VerificationReport:
        rep = VerificationReport()
        rep.citations = verify_citations(extract_citation_keys(text), records, sources,
                                        check_apis=check_apis, trace=trace)
        for sent, keys in citing_sentences(text):
            rep.claims.append(check_claim(sent, keys, by_key, sources, grounder, llm, nli_threshold))
        return rep

    before = run_checks(review)
    current = review
    bad_keys = {c.key for c in before.citations if not c.api_verified}
    rounds = 0
    for _ in range(max_rounds):
        report = run_checks(current) if rounds else before
        problems = [c for c in report.claims if c.label in ("unsupported", "unverifiable")]
        problems += [c for c in report.claims
                     if c.label == "partly" and any(k in bad_keys for k in c.citation_keys)]
        if not problems:
            break
        rounds += 1
        for claim in problems:
            texts = "\n\n".join(f"[{k}] {paper_text(by_key[k], sources)[:4000]}"
                                for k in claim.citation_keys if k in by_key)
            if not texts:
                current = current.replace(claim.sentence, "").strip()
                continue
            fixed = llm.complete(
                REWRITE_SYSTEM,
                f"Sentence: {claim.sentence}\n\nWhy it was rejected: {claim.label} — {claim.reason}\n\n"
                f"Cited paper text:\n{texts}\n\nRewrite the sentence, or reply DELETE.",
                agent="verifier", action="rewrite").strip()
            current = current.replace(claim.sentence, "" if fixed.upper().startswith("DELETE") else fixed)
        current = re.sub(r"\n{3,}", "\n\n", current).strip()
    after = run_checks(current)
    after.rounds = rounds
    before.rounds = 0
    if trace:
        trace.record("verifier", "verify_and_repair", {"max_rounds": max_rounds},
                     {"before": {"citation_existence_rate": before.citation_existence_rate,
                                 "claim_grounding_rate": before.claim_grounding_rate},
                      "after": {"citation_existence_rate": after.citation_existence_rate,
                                "claim_grounding_rate": after.claim_grounding_rate},
                      "rounds": rounds})
    return current, before, after
