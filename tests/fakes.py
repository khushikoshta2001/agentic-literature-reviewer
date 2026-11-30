"""Deterministic stand-ins for the LLM, the embedder and the scholarly APIs.

These let the whole pipeline — including the falsifier and the verifier — run and be asserted on with no
network and no GPU. The fake corpus is small but deliberately shaped so the interesting cases occur:

* one paper exists under a slightly different title (so title matching is exercised);
* one "counter-evidence" paper addresses a gap directly (so a `refuted` verdict can happen);
* the fake LLM can be told to cite a paper that does not exist (so the verifier has something to catch).
"""
from __future__ import annotations

import json
import re

import numpy as np

from alr.apis import Paper

FAKE_CORPUS = [
    Paper(title="Entity graph retrieval for multi-hop question answering", authors=["Ada Lovelace", "Alan Turing"],
          year=2022, venue="Proceedings of ACL", abstract="We retrieve passages with an entity graph and "
          "personalized PageRank on HotpotQA. We report Hit@10 of 0.81. A limitation is that we do not "
          "study news corpora.", doi="10.1/acl.2022.1", source="semanticscholar"),
    Paper(title="Dense retrieval baselines for open-domain QA", authors=["Grace Hopper"], year=2021,
          venue="EMNLP", abstract="A dual encoder is trained for passage retrieval on Natural Questions. "
          "We report Hit@10 of 0.70. We do not evaluate on news.", doi="10.1/emnlp.2021.2",
          source="semanticscholar"),
    Paper(title="Temporal reasoning over news archives", authors=["Katherine Johnson"], year=2023,
          venue="NeurIPS", abstract="We study time-sensitive questions over a news archive using "
          "publication dates, measuring accuracy. A stated limitation is the lack of graph structure.",
          doi="10.1/neurips.2023.3", source="openalex"),
    Paper(title="A lightweight graph index for news retrieval", authors=["Jean Bartik"], year=2024,
          venue="SIGIR", abstract="We build a named-entity graph over news articles and evaluate retrieval "
          "with Hit@10 on a news benchmark. We do not use publication dates.", arxiv_id="2401.00001",
          source="arxiv"),
]

# Returned ONLY by counter-evidence searches: it does the thing a gap will claim is missing.
# It is gated behind trigger words that the planner's queries never use, so it genuinely models a paper
# the main retrieval missed and only a targeted counter-search finds. If the planner could also find it,
# the falsifier would correctly skip it as "already in the corpus" and the test would prove nothing.
COUNTER_TRIGGERS = {"aware", "combines", "combine", "edges"}
FAKE_COUNTER = [
    Paper(title="Time-aware entity graphs for news question answering", authors=["Mary Jackson"], year=2025,
          venue="Proceedings of ACL", abstract="We combine publication-date edges with an entity graph over "
          "news articles and evaluate multi-hop question answering, improving Hit@10. This directly "
          "combines temporal edges with entity-graph retrieval on news.", doi="10.1/acl.2025.9",
          source="semanticscholar"),
]


class FakeEmbedder:
    """Deterministic bag-of-words embedding, so clustering and ranking are reproducible."""

    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False, batch_size=32):
        if isinstance(texts, str):
            texts = [texts]
        out = np.zeros((len(texts), 64), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z]+", t.lower()):
                out[i, sum(ord(c) for c in w) % 64] += 1.0
        if normalize_embeddings:
            out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
        return out


class FakeSources:
    """Stands in for `alr.apis.Sources`."""

    def __init__(self, corpus=None, counter=None, fail_sources=()):
        self.corpus = list(corpus if corpus is not None else FAKE_CORPUS)
        self.counter = list(counter if counter is not None else FAKE_COUNTER)
        self.clients = {"fake": object()}
        self.searches: list[str] = []
        self.fail_sources = set(fail_sources)

    def search(self, query: str, limit: int = 20):
        self.searches.append(query)
        q = set(re.findall(r"[a-z]+", query.lower()))
        pool = self.corpus + (self.counter if COUNTER_TRIGGERS & q else [])
        scored = [(len(q & set(re.findall(r"[a-z]+", (p.title + " " + (p.abstract or "")).lower()))), p)
                  for p in pool]
        scored.sort(key=lambda x: -x[0])
        return [p for s, p in scored if s > 0][:limit]

    def verify_title(self, title: str, authors=None):
        from alr.apis import norm_author, norm_title
        target = norm_title(title)
        for p in self.corpus + self.counter:
            cand = norm_title(p.title)
            if cand == target or (len(target) > 30 and cand.startswith(target[:30])):
                if authors:
                    want = {norm_author(a) for a in authors if norm_author(a)}
                    have = {norm_author(a) for a in p.authors if norm_author(a)}
                    if not (want & have):
                        return False, p, "title matched but no author overlap"
                return True, p, "title found in fake source"
        return False, None, "no source returned a matching title"


def fake_llm_client(cite_missing: bool = False, ungrounded_claim: bool = False,
                    gap_statement: str | None = None):
    """A rule-based stand-in for the LLM: inspects the system prompt and returns valid JSON or Markdown.

    cite_missing:      the drafted review cites a key that is not in the retrieved set
    ungrounded_claim:  the draft asserts a number no paper reports
    """
    gap_statement = gap_statement or ("No prior work combines publication-date edges with entity-graph "
                                      "retrieval for multi-hop question answering on news corpora.")

    def client(system: str, user: str) -> str:
        s = system.lower()
        if "plan literature reviews" in s:
            return json.dumps({
                "sub_questions": ["What retrieval methods are used?", "Which datasets are evaluated?",
                                  "Do temporal signals help?"],
                "queries": ["entity graph retrieval multi-hop", "dense retrieval open domain QA",
                            "temporal reasoning news archive", "news retrieval graph index"]})
        if "extract structured information" in s:
            has_news = "news" in user.lower()
            return json.dumps({
                "problem": "retrieval for question answering",
                "task": "multi-hop QA" if "multi-hop" in user.lower() else "QA",
                "method": "entity graph" if "graph" in user.lower() else "dense retrieval",
                "method_family": "graph" if "graph" in user.lower() else "dense",
                "datasets": ["news benchmark"] if has_news else ["HotpotQA"],
                "metrics": ["Hit@10"],
                "main_results": ["Hit@10 of 0.81"] if "0.81" in user else ["Hit@10 of 0.70"],
                "stated_limitations": ["does not study news corpora"] if not has_news
                else ["does not use publication dates"],
                "language_or_domain": "news" if has_news else "wikipedia"})
        if "name and describe clusters" in s:
            return json.dumps({"label": "Graph and dense retrieval",
                               "description": "Papers retrieving passages for question answering."})
        if "propose research gaps" in s:
            return json.dumps({"gaps": [{
                "statement": gap_statement,
                "why_it_is_a_gap": "Graph papers do not use dates and the temporal paper has no graph.",
                "evidence_papers": ["lovelace2022entity", "johnson2023temporal"],
                "kind": "uncovered_combination"}]})
        if "design searches that try to refute" in s:
            return json.dumps({"queries": ["time-aware entity graph news question answering",
                                           "temporal edges graph retrieval news"]})
        if "judge whether a specific paper addresses" in s:
            if "directly combines temporal edges with entity-graph retrieval" in user:
                return json.dumps({"addresses": "yes",
                                   "evidence_span": "This directly combines temporal edges with "
                                                    "entity-graph retrieval on news.",
                                   "reason": "The paper states it does exactly this."})
            return json.dumps({"addresses": "no", "evidence_span": None,
                               "reason": "The text does not mention combining the two."})
        if "write literature reviews" in s and "from your own knowledge" in s:
            return ("# Review\n\nGraph retrieval helps multi-hop QA [smith2019imaginary].\n\n"
                    "## References\n\n[smith2019imaginary] A Totally Invented Paper About Graphs. "
                    "J. Smith. Imaginary Conference, 2019.\n"
                    "[lovelace2022entity] Entity graph retrieval for multi-hop question answering. "
                    "Ada Lovelace. ACL, 2022.\n")
        if "write literature reviews" in s:
            keys = re.search(r"Available citation keys: ([^\n]+)", user)
            available = [k.strip() for k in keys.group(1).split(",")] if keys else []
            first = available[0] if available else "unknown2020paper"
            body = [f"# Review\n", f"Entity-graph retrieval is studied for multi-hop QA [{first}]."]
            if ungrounded_claim:
                body.append(f"That work reports a Hit@10 of 0.99 on news data [{first}].")
            if cite_missing:
                body.append("A later study extends this to news [nonexistent2030ghost].")
            return "\n\n".join(body)
        if "check whether a claim is supported" in s:
            if "0.99" in user:
                return json.dumps({"label": "unsupported", "evidence_span": None,
                                   "reason": "The text reports no such number."})
            return json.dumps({"label": "supported", "evidence_span": "We report Hit@10 of 0.81.",
                               "reason": "The text states this."})
        if "correct sentences in a literature review" in s:
            return "DELETE" if "0.99" in user else "Entity-graph retrieval is studied for multi-hop QA."
        return "OK"

    return client
