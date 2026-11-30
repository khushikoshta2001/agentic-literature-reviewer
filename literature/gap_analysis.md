# Gap analysis

Literature check done on 2026-11-28. Sources: arXiv (abstract pages and full HTML), OpenReview, Crossref,
the ACL Anthology, plus web search. DBLP served a bot challenge and the Semantic Scholar API returned
HTTP 429 without a key, so citation-graph sweeps relied on web search and on the reference lists of the
survey below. Four papers were read in depth: PaperQA2, OpenScholar, SGHA, and a 2026 survey of autonomous
research agents. Per-paper detail is in `literature_notes.md`; what each API returned is in
`verification_log.md`.

## What is already done

1. **Grounded literature synthesis with citations is solved well enough to be a baseline, not a contribution.**
   - **PaperQA2** (`skarlinski2024paperqa2`) is an agentic RAG system over full texts: paper search, dense
     retrieval with LLM reranking and contextual summarization, answer generation, citation traversal. On
     LitQA2 (248 multiple-choice questions) it reports **precision 85.2% ± 1.1%** and **accuracy
     66.0% ± 1.2%**, against 9 human experts at **precision 73.8% ± 9.6%** (superhuman precision,
     p = 0.0036; accuracy indistinguishable, p = 0.66) *(read)*.
   - **OpenScholar** (`asai2024openscholar`) retrieves over a 45M-paper datastore, reranks, then runs a
     self-feedback loop of up to 3 feedback items, and inserts citations post hoc where a citation-worthy
     statement lacks one *(read)*.
2. **Citation fabrication is already quantified.** OpenScholar's Table 3 measures the share of cited papers
   whose titles do not exist: **GPT-4o 78.7% (CS) and 94.8% (Bio)**, Llama 3.1 8B 92.1% / 97.6%, and
   **OpenScholar-8B 0.0%** in both *(read)*. Two cautions we carry into our own writing: the paper's abstract
   says "78–90%", which does **not** match its own Table 3, so we cite the table; and the 0.0% is a
   *non-existent-title* rate measured by the authors checking titles, not a claim that the citations support
   the sentences they are attached to. On citation F1, OpenScholar-8B is **below** PaperQA2 on 3 of 4 subsets
   (47.9 vs 48.0 CS, 42.8 vs 47.2 multi, 50.8 vs 56.7 bio, 56.8 vs 56.0 neuro) *(read)*.
3. **Survey generators exist**: STORM (perspective-driven question asking with simulated expert personas),
   AutoSurvey (parallel outline and section drafting with a re-polishing pass), LitLLM (plan-then-generate
   related-work writing).
4. **The "verification gap" is already named as the field's bottleneck.** The 2026 survey
   (`ding2026autonomous`) screens 125 works and codes 26 in full. Of 24 runnable systems, **83% release
   code, 38% release seeds or traces, and only 38% report any novelty-verification method**; it finds **no
   system in its corpus with an externally validated in-loop oracle** *(read)*. Its stated open problems
   include novelty auditing at literature scale "without treating LLM self-judgment as sufficient" and
   independent agent review separate from the generator. It also states that no widely adopted survey
   generator certifies its citation graph is free of fabricated or misattributed references.
5. **Gap proposal with a skeptic agent already exists — this is the closest prior work.**
   **SGHA** (`gharat2026sgha`, preprint, Aug 2026) builds a typed evidence multigraph from a topic-bounded
   corpus, detects candidate gaps from structural motifs, and verifies them with four role agents plus a
   critic: **Support** ("identifies evidence that the gap is grounded in the corpus"), **Skeptic** ("looks
   for nearby counterevidence or possible resolutions"), **Feasibility**, and **Mechanism**, behind a
   deterministic gate. It runs on a local open-weight 9B model (Qwen3.5-9B) and reports 39 verified gaps and
   15 formal problem statements over 1,250 papers in five ML domains, scoring 5.99 overall against
   AI-Scientist-v2's 4.55 with the same local model, on a 10-criterion rubric judged by five hosted LLMs
   *(read)*.

   **So "an agent that proposes research gaps and then looks for counter-evidence" is not new.** Our project
   question has to be narrower than the brief's original framing, and the README says so.

## What we did not find prior work on

Against SGHA specifically, three things differ, and they are the only contributions we claim:

1. **Falsification by targeted *external* search.** SGHA's skeptic reasons over the **already-selected
   corpus** and its evidence graph; no external API query is made during verification, and the paper itself
   notes its corpus screen is not an external novelty proof *(read)*. Ours issues **new** queries to
   Semantic Scholar, arXiv and OpenAlex that are *written to find papers which already address the candidate
   gap*, reads the hits, and assigns an explicit verdict — **supported / partially addressed / refuted** —
   with the evidence listed. SGHA has no per-agent verdict labels of this kind; pass/fail comes from a
   numeric gate *(read)*.
2. **An ablation of the falsifier.** SGHA reports no ablation of its skeptic or of its verification gate
   (its only sensitivity studies are model size and corpus size) *(read)*. We measure gaps proposed with and
   without the falsifier, on the same topics, and store a labelling template so the comparison can be
   human-scored rather than LLM-scored.
3. **Citation existence checked against an API-verified set, with the verifier ablated.** PaperQA2 grounds
   by construction but describes no separate existence check; OpenScholar's citation verification is the
   generator checking itself, and its 0% figure comes from the authors' post-hoc title check rather than
   from a component of the system *(read)*. We require every cited paper to be present in the
   retrieved/API-verified set with a title and author match, and we report the citation existence rate
   **with and without the verifier agent**, which is the number the survey says nobody reports.

We did not find a system that combines all three: external counter-evidence search with explicit gap
verdicts, an ablation showing what the falsifier changes, and an externally-checked citation existence rate
reported with the verifier switched off as the control. We state this as "we did not find", not as "first".

## Closest papers and why this is not a duplicate

| Paper | What overlaps | What differs from ours |
|---|---|---|
| SGHA, preprint 2026 (`gharat2026sgha`) | gap discovery + a skeptic that seeks counter-evidence; local open-weight LLM | skeptic is **corpus-internal with no external search**; no supported/partially-addressed/refuted verdicts; no ablation of the skeptic; no citation-existence check; no human labelling (all LLM judges) |
| PaperQA2 (`skarlinski2024paperqa2`) | agentic retrieval with grounded citations; contradiction detection (ContraCrow) | detects contradictions **within** papers, not whether a proposed gap is already filled; no separate citation-existence verification; proposes no gaps |
| OpenScholar (`asai2024openscholar`) | retrieval + self-feedback, citation insertion, hallucination measurement | citation check is the generator checking itself; the 0% hallucination figure is an author-run post-hoc title audit, not a system component; proposes no gaps |
| STORM / AutoSurvey / LitLLM | generating a structured review from retrieved literature | per the survey, none certifies its citation graph; none proposes or falsifies gaps |
| Survey of research agents (`ding2026autonomous`) | names the verification gap and the open problems | a survey: it measures the field rather than building a system; it is the source of our evaluation targets |

## Scope changes from the original plan, and why

- **The project question is narrowed.** The brief asked whether an agent system "can propose research gaps
  and then try to falsify them". Because SGHA already does gap proposal with a skeptic, our question becomes:
  *does falsification by **targeted external counter-evidence search** change which gaps survive, compared
  with the same system without it?* That is an ablation question with a measurable answer, and it is the one
  SGHA leaves open.
- **Evaluation is honest about who labels.** SGHA's quality numbers come from five hosted LLM judges with no
  human labelling. For gap quality we therefore ship a **CSV template for human labelling and do not fill
  it in**; any LLM-judged number is reported as LLM-judged.
- **We re-use this session's own literature work as a test case.** Projects 1 and 2 of this collection each
  required a manual literature check with a verified reference list and a gap analysis. Those become natural
  evaluation topics in `examples/`, clearly marked as machine-generated and unverified by a human.

## What could not be verified

- Journal/venue status for PaperQA2 and OpenScholar: both arXiv pages show no journal reference, and we could
  not confirm the Nature version of OpenScholar that a secondary source mentions. Both are cited as
  preprints until confirmed.
- The exact configuration of PaperQA2's agent LLM: its own paper indicates `gpt-4-turbo-2024-04-09`, while
  OpenScholar describes PaperQA2 as GPT-4o-based. We do not rely on either.
- SGHA's appendix tail (survival-score formula, parts of its agent schemas) was not read in full, and parts
  of the survey's sections 6.1/6.3 were read only through a model-extracted summary rather than verbatim.
  Statements drawn from those are marked in `literature_notes.md`.
- A full citation-graph sweep for "systems that falsify proposed research gaps by external search": DBLP was
  blocked and Semantic Scholar rate-limited, so a system we did not surface could exist. Searches used:
  "LLM agent research gap falsification counter-evidence", "PaperQA2 OpenScholar STORM AutoSurvey LitLLM
  citation hallucination verification", and follow-ups from the survey's reference list.
