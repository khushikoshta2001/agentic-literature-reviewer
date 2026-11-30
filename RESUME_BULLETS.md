# Resume bullet drafts

Numbers here must appear in a file under `results/`. Bullets whose numbers are not yet measured are listed
under **not yet available** rather than written with placeholders.

## Available now (design and engineering, no measured rates needed)

- Built a seven-agent literature-review system on local open models (Ollama) that writes a cited review from
  live Semantic Scholar / arXiv / OpenAlex queries, proposes research gaps from a coverage matrix over
  extracted attributes, and then **attacks its own gaps with targeted counter-evidence searches**, labelling
  each one supported / partially addressed / refuted with the evidence listed; every agent step is written
  to an append-only JSON trace so any sentence in the review can be traced to the steps that produced it.
  *(src/alr/, runs/*/full/trace.json)*

- Positioned the work honestly against prior art rather than overclaiming: identified that SGHA (arXiv 2026)
  already pairs gap discovery with a counter-evidence skeptic, and narrowed the contribution to the three
  things it leaves open — **external** counter-evidence search (SGHA's skeptic never issues a query),
  an **ablation of the falsifier** (SGHA reports none), and **citation existence checked against API records
  with the verifier ablated**, which a 2026 survey of 35 research-agent papers reports that no system does.
  *(literature/gap_analysis.md, literature/literature_notes.md, 27 API-verified references)*

- Hardened the system against the failure modes that make such pipelines untrustworthy, each caught by
  running against the live APIs and covered by a regression test: arXiv phrase-search returning **0 results
  where AND-ed terms return 5** (which had removed arXiv from every search), OpenAlex abstracts arriving
  empty because they are stored as an inverted index (which made the reader skip those papers while still
  counting them, biasing the gap agent towards "nobody studied this"), and author matching that mangled
  accented names (`Gutiérrez` to `rrez`, failing verification for every non-ASCII author).
  *(36 CPU tests with mocked LLM and APIs; tests/test_core.py, tests/test_pipeline.py)*

## Measured results at the designed budget (llama3.1:8b and qwen3:14b on A100, 11 runs each) — preferred

- Evaluated the reviewer across three backbones (3B, 8B, 14B) on an HPC cluster, serving each model on its
  own A100 and routing scholarly-API traffic through an SSH SOCKS tunnel from offline compute nodes: with
  `qwen3:14b` all **105 of 105** multi-agent citations matched an API record, while single-prompt baselines
  either invented most references (8B: 3 of 13 real) or cited nothing at all (14B).
  *(results/models/model_comparison.csv)*

- Replaced self-graded grounding with an independent NLI check and reported the gap it exposed: the 3B
  model graded its own claims **81.7%** grounded, while the NLI cross-encoder rated the 14B model's claims
  **50.1%** grounded before repair and **76.4%** after, with 17 of 125 claims removed by the repair loop.
  *(results/models/model_comparison.csv, results/models/per_run.csv)*

- Showed the counter-evidence falsifier discriminates once the model and budget are adequate: it refuted
  all 4 of the 3B model's gaps but **13 of 30** for each larger model, and separated untested from tested
  "open" gaps: 11 of the 14B model's 16 open gaps survived at least one counter-paper, against 4 of 17 for
  the 8B model.
  *(results/models/model_comparison.csv, results/model_qwen3_14b/gaps_all.csv)*

## Measured results (llama3.2:3b, two topics, four conditions, reduced budget)

- Quantified what retrieval grounding buys: a single-LLM baseline with no tools produced **1 verifiable
  citation out of 14 (7%)** — including near-miss titles for real datasets that a skimming reader would not
  catch — against **12 of 12 (100%)** for the multi-agent system, every one checked by string match against
  Semantic Scholar / arXiv / OpenAlex rather than by a model.
  *(results/runs_summary.csv, results/derived_values.csv)*

- Showed that a verifier's headline grounding rate can be misleading and reported it honestly: the repair
  loop raised claim grounding from **0.80 to 1.00** and **0.83 to 1.00** on two topics, but the claim counts
  fell from 10 to 8 and 6 to 5 — it reached 100% by **deleting** ungrounded sentences, not correcting them.
  *(results/ablations.csv, runs/*/full/verification_{before,after}.json)*

- Made local open models viable for schema-constrained agent work: **182 structured calls to a
  3-billion-parameter model with 7 retries (3.8%) and zero unrecoverable failures**, after six targeted
  repairs (reply skeleton, schema-echo detection, envelope coercion, closing unterminated JSON, trimming
  over-long bounded fields, outermost-bracket selection) — each found by running against the live system and
  each covered by a regression test, under the rule *repair shape, never content*.
  *(results/schema_reliability.csv, 53 tests)*

## Not yet available

- **Gap quality with vs without the falsifier.** The falsifier refuted 4 of 4 gaps, but that reflects a 3B
  model writing gaps too vague to falsify, not a finding about the literature. The verdict distribution is
  meaningless until a human labels whether the gaps were worth proposing, and
  `results/gap_quality_labelling_template.csv` ships empty for that reason.
- **Retrieval coverage against published surveys** — needs `results/survey_coverage.csv`, which requires a
  human to supply each survey's reference list.

## Numbers that are NOT ours to claim

- **Gap quality and claim correctness are not scored here by an LLM.** The templates
  (`results/gap_quality_labelling_template.csv`, `results/claims_for_manual_labelling.csv`) ship with empty
  `human_*` columns and a checklist test asserts they stay empty. Any bullet about gap quality must wait for
  real human labels and say so.
- Prior-work figures quoted in the README (PaperQA2's 85.2% precision, OpenScholar's 78.7%/94.8% GPT-4o
  fabrication rates) belong to those papers and are cited as theirs, never as results of this system.
