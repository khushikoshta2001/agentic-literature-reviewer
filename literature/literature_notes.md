# Literature notes: multi-agent literature review with gap falsification

Every entry was checked on 2026-11-28 against OpenReview, Crossref or the arXiv API; what each source
returned is recorded per entry in `verification_log.md`. BibTeX keys refer to `references.bib`. "Preprint"
means no peer-reviewed venue was found. Statements marked *(read)* come from the paper's own text or tables,
read during this check; four papers were read in depth (PaperQA2, OpenScholar, SGHA and the research-agent
survey). Everything else comes from the abstract and is marked as such by the absence of *(read)*.

## A. The closest prior work: gap discovery with a skeptic

**gharat2026sgha**: SGHA — Evidence-Grounded Research Problem Discovery with Local Language Models (preprint, arXiv 2608.17501, Aug 2026)
- What: builds a typed evidence multigraph from a topic-bounded corpus (relations such as `assumes`,
  `fails_under`, `limited_by`, `not_addressed_by`, `contradicts`), detects candidate gaps from structural
  motifs, and verifies each with four role agents plus a critic behind a deterministic gate: **Support**
  ("identifies evidence that the gap is grounded in the corpus"), **Skeptic** ("looks for nearby
  counterevidence or possible resolutions"), **Feasibility**, **Mechanism** *(read)*.
- Model: a frozen local Qwen3.5-9B, no fine-tuning; five hosted LLMs act as post-hoc judges *(read)*.
- Scale and results: 1,250 papers over five ML domains (250 each), 8,634 evidence tuples → 39 verified gaps
  → 15 formal problem statements. On a 10-criterion rubric judged by five LLMs it scores 5.99 overall
  against AI-Scientist-v2 at 4.55 with the same local model and 5.84 with Claude Opus *(read)*.
- **Limitations that define our contribution** *(read)*: its verification is **corpus-internal** — no
  external API query is made during verification, and the paper states its corpus screen is not an external
  literature novelty proof; the role agents carry **no verdict labels** (pass/fail comes from a numeric
  gate); there is **no ablation** of the skeptic or of the verification gate (only model-size and
  corpus-size sensitivity); there is **no citation-existence check**; and there is **no human labelling** —
  all quality numbers are LLM-judged, which the paper says is "post hoc evaluation" only.
- Relation: this is the paper our project must be differentiated from, and the reason the project question
  was narrowed. See `gap_analysis.md`.

## B. Grounded literature synthesis (the baselines)

**skarlinski2024paperqa2**: Language agents achieve superhuman synthesis of scientific knowledge (preprint, arXiv 2409.13740)
- What: an agentic RAG system with tools — paper search, Gather Evidence (top-k dense retrieval, k=30, then
  LLM reranking and contextual summarization), answer generation, and citation traversal over Semantic
  Scholar and Crossref *(read)*.
- Key results on LitQA2 (248 multiple-choice questions, answers matched by cited DOI): **precision
  85.2% ± 1.1%**, **accuracy 66.0% ± 1.2%**, "insufficient information" chosen 21.9% of the time, against 9
  human experts at precision **73.8% ± 9.6%** and accuracy 67.7% ± 11.9% — superhuman precision
  (p = 0.0036), indistinguishable accuracy (p = 0.66) *(read)*.
- ContraCrow (contradiction detection): on ContraDetect at threshold 8, accuracy 73%, precision 88%, AUC
  0.842; applied to 93 biology papers it flags 6.85% of 3,180 claims, and experts agreed with **70%** of 100
  flagged claims *(read)*.
- Limitation for us: it describes **no separate citation-existence check** (grounding is by construction),
  and it **proposes no research gaps** — contradiction detection is about disagreement *within* the
  literature, not about whether a proposed gap is already filled *(read)*.
- Relation: the strongest grounded-synthesis baseline, and the source of our "existence check is not the
  same as grounding" distinction.

**asai2024openscholar**: OpenScholar — Synthesizing Scientific Literature with Retrieval-augmented LMs (preprint, arXiv 2411.14199)
- What: retrieval over a 45M-paper datastore (peS2o v3, 234–237M passages) with a continually pretrained
  Contriever, a BGE cross-encoder reranker, and a **self-feedback loop** of up to 3 feedback items; a
  trained Llama-3.1-8B generator; citations are inserted post hoc where a citation-worthy sentence lacks
  one *(read)*.
- **Citation fabrication, Table 3** (share of cited papers whose titles do not exist): GPT-4o **78.7%** (CS)
  and **94.8%** (Bio); Llama 3.1 8B 92.1% / 97.6%; Llama 3.1 70B 78.1% / 96.6%; **OpenScholar-8B 0.0%** in
  both *(read)*.
- **Two corrections we carry** *(read)*: the abstract's "78–90%" range for GPT-4o does **not** match its own
  Table 3 (78.7%–94.8%), so we cite the table; and the 0.0% is a non-existent-**title** rate measured by the
  authors checking titles, not a system component and not a claim that citations support their sentences.
  On citation F1, OpenScholar-8B is **below** PaperQA2 on 3 of 4 subsets (47.9 vs 48.0 CS, 42.8 vs 47.2
  multi, 50.8 vs 56.7 bio, 56.8 vs 56.0 neuro) *(read)*.
- Stated limitation *(read)*: "OpenScholar does not consistently retrieve the most representative or
  relevant papers for certain queries." It proposes no gaps.
- Relation: the reference point for citation hallucination rates, and the reason our existence check is
  external rather than a self-check.

**shao2024storm**: STORM (NAACL-HLT 2024). Reframes pre-writing as perspective-driven question asking,
simulating expert personas to interrogate a topic before drafting a Wikipedia-like article. Per
`ding2026autonomous`, it is the progenitor of the survey-generation cluster and certifies no citation graph.

**wang2024autosurvey**: AutoSurvey (NeurIPS 2024). Parallel outline and section drafting with a re-polishing
pass, trading global coherence for coverage of hundreds of references.

**agarwal2024litllm**: LitLLM (preprint, arXiv 2402.01788). A retrieval-augmented plan-then-generate toolkit
that conditions related-work generation on a structured sentence plan.

**liu2023relatedwork**: Automatic Related Work Generation: A Meta Study (preprint). Surveys the related-work
generation task and its evaluation, which is the task our synthesizer performs.

## C. The verification gap (our evaluation targets)

**ding2026autonomous**: Autonomous Research Agents — A Survey of AI Scientists and the Verification Gap (preprint, arXiv 2608.05179)
- What: screens 125 candidate works and codes 26 in full (24 runnable systems plus 2 position papers) along
  seven audit dimensions, with autonomy levels L0–L5 *(read)*.
- Key numbers: of the 24 runnable systems, **83% release code**, **38% release seeds or traces**, and only
  **38% report any novelty-verification method**; among nine closed-loop systems, seven are mechanical
  reruns; it finds **no system with an externally validated in-loop oracle** *(read)*.
- Key statements *(read)*: "reported evaluations mostly measure task completion and infer scientific value";
  "we found no system that reports independent validation that its novelty check is itself reliable"; and,
  of survey generators, that none "certifies that its citation graph is free of fabricated or misattributed
  references".
- Open problems it lists *(read)*: proxy-to-truth validation for closed loops, closed-loop verifiers,
  **novelty auditing at literature scale without treating LLM self-judgment as sufficient**, **independent
  agent review separate from the generator**, contamination-resistant evaluation, and preregistration.
- Relation: the source of the metrics this project reports, and the justification for ablating the verifier
  rather than only reporting the system with it switched on.

## D. Citation attribution and claim grounding (the verifier's methods)

**liu2023verifiability**: Evaluating Verifiability in Generative Search Engines (Findings of EMNLP 2023).
Human audit of generative search engines finding that citations frequently fail to support their
statements. The precedent for separating "the cited source exists" from "the cited source supports this".

**gao2023alce**: ALCE — Enabling Large Language Models to Generate Text with Citations (EMNLP 2023).
Automatic evaluation of citation recall and precision via entailment, the metric family our grounding rate
belongs to.

**rashkin2023attribution**: Measuring Attribution in Natural Language Generation Models (Computational
Linguistics 2023). The AIS framework: a formal definition of whether a statement is attributable to a source.

**bohnet2022attributedqa**: Attributed Question Answering (preprint). Evaluation and modelling for
attributed QA, including the use of NLI models as automatic attribution judges.

**wadden2020scifact**: SciFact — Fact or Fiction: Verifying Scientific Claims (EMNLP 2020). Scientific claim
verification with rationale selection: the task our claim-grounding step approximates.

**wadden2022scifactopen**: SciFact-Open (Findings of EMNLP 2022). Open-domain scientific claim verification
over a large corpus, which is closer to our setting than the closed SciFact setup.

**wadden2022multivers**: MultiVerS (Findings of NAACL 2022). Claim verification with weak supervision and
full-document context.

**wright2022generating**: Generating Scientific Claims for Zero-Shot Scientific Fact Checking (ACL 2022).
Turning statements into checkable claims, which is what our verifier does to each citing sentence.

**williams2018mnli**: MultiNLI (NAACL-HLT 2018) and **nie2020anli**: Adversarial NLI (ACL 2020). The training
data behind the off-the-shelf entailment model used as the default grounding backend.

**huang2025hallucination**: A Survey on Hallucination in Large Language Models (ACM TOIS). Taxonomy of
hallucination types and mitigations; situates citation fabrication within the broader problem.

## E. Idea and hypothesis generation (adjacent, not the same task)

**lu2024aiscientist**: The AI Scientist (preprint). An end-to-end loop from idea to paper with automated
review. Per `ding2026autonomous`, its novelty check is the generator judging itself.

**baek2025researchagent**: ResearchAgent (NAACL-HLT 2025). Iterative research idea generation over
literature with reviewing agents, using Semantic Scholar retrieval. Named by SGHA as prior work that does
not integrate structural gap detection with corpus-level verification.

**si2025novelideas**: Can LLMs Generate Novel Research Ideas? (ICLR 2025). A large human study with 100+ NLP
researchers comparing LLM and human ideas — the methodological reference for why gap quality needs *human*
labels, which is why our templates ship empty.

**zhou2024hypothesis**: Hypothesis Generation with Large Language Models (NLP4Science at EMNLP 2024).
Generates hypotheses from data rather than gaps from a literature corpus.

**liang2024feedback**: Can LLMs Provide Useful Feedback on Research Papers? (NEJM AI 2024). Large-scale
analysis of LLM review feedback; relevant to how far an LLM judge can be trusted on scientific text.

## F. Infrastructure

**lo2020s2orc**: S2ORC (ACL 2020) and **ammar2018literaturegraph**: Construction of the Literature Graph in
Semantic Scholar (NAACL-HLT 2018, industry track). The corpus and graph behind the Semantic Scholar API we
query.

**priem2022openalex**: OpenAlex (preprint). The fully-open scholarly index used as our third source, and the
only one of the three with no key requirement for reasonable throughput.
