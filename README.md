# Multi-agent literature reviewer with gap falsification

A multi-agent system that writes a literature review from live scholarly APIs, proposes research gaps, and
then **attacks its own gaps with targeted counter-evidence searches** before reporting them. Runs on local
open models through Ollama; any OpenAI-compatible endpoint is optional.

**Status.** Every number in the Results section comes from a file in [`results/`](results/); each table
names its source. Tables stay empty until a real run fills them.

## The question, narrowed honestly

The obvious framing — "can an agent propose research gaps and then try to falsify them?" — is **already
answered in the affirmative by prior work**. SGHA (arXiv, Aug 2026) proposes gaps from a corpus and verifies
each with a **skeptic agent that looks for counter-evidence or possible resolutions**, on a local 9B model.
So that is not the contribution here, and [`literature/gap_analysis.md`](literature/gap_analysis.md) says so
plainly.

What SGHA leaves open, and what this project measures:

1. **Falsification by *external* search.** SGHA's skeptic reasons over the corpus it already selected and
   issues no new query; the paper notes its screen is not an external novelty proof. Ours writes queries
   *designed to find papers that already solve the gap*, runs them against Semantic Scholar / arXiv /
   OpenAlex — which can return papers the retriever never saw — and assigns an explicit verdict:
   **supported / partially addressed / refuted**, with the evidence listed.
2. **An ablation of the falsifier.** SGHA reports none (its sensitivity studies are model and corpus size).
   Here `--condition no_falsifier` is a first-class run, so what the falsifier changes is measurable.
3. **Citation existence checked externally, with the verifier ablated.** PaperQA2 grounds by construction
   but has no separate existence check; OpenScholar's citation check is the generator checking itself, and
   its 0% hallucination figure comes from an author-run post-hoc title audit, not a system component. Here
   every cited paper must match an API record by title **and** author, decided by string matching rather
   than by a model, and the rate is reported **with and without** the verifier.

## Architecture

```mermaid
flowchart TD
    T([topic]) --> P[Planner agent<br/>sub-questions + search queries]
    P --> R[Retriever agent<br/>Semantic Scholar / arXiv / OpenAlex<br/>dedupe, embed, rank by<br/>relevance + venue + citations]
    R --> RD[Reader agent<br/>per-paper schema extraction<br/>full text where available<br/>validated JSON, bounded retries]
    RD --> SY[Synthesizer agent<br/>embedding clusters, LLM taxonomy labels<br/>comparison table, draft review]
    RD --> G[Gap agent<br/>coverage matrix over<br/>task x method x dataset x domain<br/>+ aggregated stated limitations]
    G --> F{Falsifier agent}
    F -->|writes counter-queries| API[(scholarly APIs<br/>fresh searches)]
    API -->|papers the retriever<br/>never saw| F
    F --> V1[verdict per gap:<br/>supported / partially addressed / refuted]
    SY --> VE{Verifier agent}
    VE -->|a. citation existence<br/>title + author vs API record<br/>string match, no LLM| VC[citation existence rate]
    VE -->|b. claim grounding<br/>NLI entailment or LLM judge<br/>+ evidence span| VG[claim grounding rate]
    VC --> RP[bounded repair loop<br/>rewrite or drop ungrounded claims]
    VG --> RP
    RP --> OUT
    V1 --> OUT
    OUT[["review.md · references.bib<br/>comparison_table.csv · gaps.md<br/>trace.json (every agent step)"]]

    classDef agent fill:#257de0,stroke:#191919,color:#ffffff
    classDef data fill:#f2f2f2,stroke:#666666,color:#191919
    class P,R,RD,SY,G,F,VE agent
    class T,API,OUT,VC,VG,V1,RP data
```

Every agent step is appended to a JSONL trace as it happens and collected into `trace.json`: inputs,
outputs, model, duration, retry count and any schema-validation failure. A claim in the review can be traced
back to the steps that produced it, and a crash leaves the history intact.

## What each agent does

| Agent | Output | Notes |
|---|---|---|
| **Planner** | sub-questions + keyword queries | never names papers, so it cannot seed a hallucination |
| **Retriever** | ranked, deduplicated papers | dedupe by DOI → arXiv id → normalised title; ranking is explicit (cosine relevance + top-venue bonus + log citations), no LLM judges relevance; optional `top_venue_only` filter |
| **Reader** | one validated JSON record per paper | problem, task, method, datasets, metrics, results, **author-stated** limitations, language/domain; records whether full text or only the abstract was used |
| **Synthesizer** | taxonomy, comparison table, draft review | k-means clusters get LLM labels; the comparison table is built from extractions with no LLM involved; the draft may only use the citation keys it is given |
| **Gap** | candidate gaps with evidence | coverage matrix over task × method family × dataset × domain; a gap is only proposed for an empty cell whose individual values are each attested ≥2 times, so "nobody combined these" is distinguished from "nobody works on this" |
| **Falsifier** | verdict + counter-evidence per gap | counter-queries → fresh API searches → per-paper assessment with a quoted span → verdict |
| **Verifier** | existence rate, grounding rate, repaired review | existence is decided by string matching against API records; grounding by NLI entailment (default) or an LLM judge |

## Conditions

| Condition | What changes | Why |
|---|---|---|
| `full` | everything on | the system |
| `no_verifier` | the draft is measured but never repaired | what verification buys |
| `no_falsifier` | gaps are proposed with no verdicts | what falsification buys |
| `single_agent` | one LLM prompt, no retrieval, no tools | how often an LLM asked for a cited review simply invents the papers |

## How to run

```bash
python3.10 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.1:8b
make test     # 33 CPU tests with mocked LLM and mocked APIs: no network, no GPU
make smoke    # all four conditions end to end on mocks, under a second
make review TOPIC="your topic here"
make evaluate # every condition for every configured topic -> results/

# model comparison: the same evaluation per backbone, then the cross-model table
python run.py --stage evaluate --model llama3.1:8b --tag model_llama3.1_8b   # -> runs/ and results/model_llama3.1_8b/
python run.py --stage evaluate --model qwen3:14b --tag model_qwen3_14b
python scripts/model_comparison.py                                           # -> results/models/
```

The 8B and 14B runs used one Ollama server per A100 on PARAM Rudra. Its compute nodes have no internet, so
the scholarly API calls went through an SSH SOCKS tunnel to a login node (`HTTPS_PROXY=socks5h://...`, which
`requests` honours once `pysocks` is installed).

**Rate limits are the main practical obstacle.** The unauthenticated Semantic Scholar endpoint returns
HTTP 429 under any real load — it did so repeatedly while this project was being built — and arXiv throttles
bursts of title queries. Each client therefore enforces a minimum interval, retries 429/5xx with exponential
backoff, and **caches every response on disk**, so a resumed run makes no repeat calls. A source that fails
never aborts a run: the retriever merges whatever the others returned and the trace records the failure.
Set `S2_API_KEY` for a usable Semantic Scholar rate limit (see `.env.example`).

**Privacy.** No user identity is sent to any API. OpenAlex offers a "polite pool" in exchange for a contact
address; that is opt-in via `OPENALEX_MAILTO` and unset by default.

## Evaluation

| Metric | How | Script |
|---|---|---|
| Citation existence rate, with vs without the verifier | share of cited papers matching an API record on title + author | built in (`verification_*.json`) |
| Claim grounding rate, with vs without the verifier | NLI entailment or LLM judge over the cited paper's text | built in |
| 30 claims for manual labelling | sampled, with **empty** human columns | `scripts/sample_claims.py` |
| Retrieval coverage vs a published survey | fraction of the survey's reference titles present in `references.bib` | `scripts/survey_coverage.py` |
| Gap quality, with vs without the falsifier | CSV template with **empty** human columns | built in (`gap_quality_labelling_template.csv`) |

**Who labels what.** Gap quality and claim correctness are *not* scored by an LLM here. SGHA's quality
numbers come from five hosted LLM judges with no human labelling; we do not repeat that and call it ground
truth. The templates ship empty on purpose — filling them in is a human's job, and inventing those labels
would be fabricating results.

## Results

**One-line answer.** Retrieval grounding is what makes citations real: across every model, the multi-agent
system's citations exist (**105 of 105** with `qwen3:14b`), while a single prompt with no tools invents most of
its references or, with the 14B model, cites nothing at all. An independent NLI check shows the reviews are
far from fully grounded (**50.1%** of claims before repair with `qwen3:14b`), and the repair loop raises that
to **76.4%** partly by deleting sentences. With the designed budget the falsifier no longer refutes
everything: it keeps **16 of 30** gaps open with `qwen3:14b`, though most of the 8B model's "open" gaps are
open only because the counter-search found nothing to read.

### Scaling up: the designed configuration with 8B and 14B models

The first evaluation (sections further below) used `llama3.2:3b` on CPU with a reduced budget: 4 queries,
6 papers, abstracts only, 2 gaps per topic, and an LLM judge grading its own grounding. We re-ran the
**designed configuration** (`configs/default.yaml`: 10 queries, 25 papers, full text where available,
6 gaps, an NLI cross-encoder for grounding) with `llama3.1:8b` and `qwen3:14b` on A100 GPUs, over the two
main topics in all four conditions plus three coverage topics in `full`: 11 runs per model
(`results/models/model_comparison.csv`, `scripts/model_comparison.py`).

| | `llama3.2:3b` (reduced, CPU) | `llama3.1:8b` | `qwen3:14b` |
|---|---|---|---|
| Papers read per review | 6.0 | 22.6 | 25.0 |
| Multi-agent citations found in an API record | 12 / 12 | 70 / 76 | **105 / 105** |
| Single-prompt citations found in an API record | 1 / 14 | 3 / 13 | none cited |
| Claim grounding before → after repair | 0.817 → 1.0 (self-graded) | 0.716 → 0.823 (NLI) | 0.501 → 0.764 (NLI) |
| Claims before → after repair | 16 → 13 | 84 → 92 | 125 → 108 |
| Gaps: supported / partially / refuted | 0 / 0 / 4 | 17 / 0 / 13 | 16 / 1 / 13 |
| Supported gaps with no counter-paper read | 0 | **13 of 17** | 5 of 16 |
| Counter-papers read per gap | 6.0 | 3.3 | 4.1 |
| Structured calls; retried; unrecoverable | 182; 3.85%; 0 | 562; 2.67%; 2.14% | 613; 0; 0 |

What changes with a larger model and the full budget:

- **Citations stay real.** The six 8B citations without an API match all come from one run
  (parameter-efficient fine-tuning, 1 of 7 matched) in which Semantic Scholar returned HTTP 429 and arXiv
  HTTP 400 for the whole run, leaving the verifier one source to check against. The papers themselves came
  from the retriever, so these are verification failures rather than invented references; we still count
  them as unverified. The arXiv 400 is a bug in our query builder: the boolean word "and" in a generated
  query becomes the term `all:AND`. It is documented under Limitations rather than fixed after the runs.
- **The single-prompt baseline fails differently by model.** The 8B model invented 10 of 13 references.
  The 14B model wrote fluent reviews with no references at all, so it invented nothing but gave a reader
  nothing to check. Either way, only retrieval produces a checkable bibliography.
- **Grounding measured independently is much lower than self-graded grounding.** The NLI cross-encoder
  finds 50.1% of the 14B model's claims supported before repair, against the 3B model's 81.7% when it graded
  itself. Repair helps (to 76.4% for the 14B model) but does not reach full grounding with either model.
  The 8B repair loop rewrote and added sentences (84 → 92); the 14B loop removed 17 (125 → 108), so part
  of its gain is deletion, as with the 3B model.
- **The falsifier now discriminates, with a caveat.** It refuted all 4 of the 3B model's gaps but only 13 of
  30 for each larger model. A "supported" verdict, however, only means the counter-search found nothing:
  for the 8B model 13 of its 17 supported gaps had **no** counter-paper read at all (searches empty or
  APIs down), so they are untested rather than open. For the 14B model that is 5 of 16, so 11 of its open
  gaps survived at least one paper written to refute them. Gap quality and the assessor both still need
  a human: the 14B model proposed an incoherent gap (prompting-based hallucination detection on HotpotQA, a
  text-only dataset, "in vision-language settings"), and the falsifier marked it refuted on the strength of
  a vision-language hallucination paper that matches only part of it.
- **Schema reliability depends on the model.** `qwen3:14b` produced valid JSON on all 613 structured calls
  without a retry; `llama3.1:8b` needed retries on 2.67% and failed 2.14% after retries.

**The sections below report the first, reduced-budget `llama3.2:3b` evaluation** (`results/runs_summary.csv`,
`results/ablations.csv`). The model is named in every table because these figures are model-dependent and
should not be read as properties of the architecture.

### Citation existence: the single biggest effect

| Condition | Citations | Verified against an API record | Rate |
|---|---|---|---|
| `single_agent` (one prompt, no tools) | 14 | **1** | **7%** |
| multi-agent (`full`) | 12 | **12** | **100%** |

The one survivor was *Attention Is All You Need*. Everything else was invented, and the failures are the
dangerous kind — plausible titles for papers that do not exist, and **near-miss titles for real work**:
the baseline cited "NewsQA: A Dataset for News Question Answering" (the real paper is *NewsQA: A Machine
Comprehension Dataset*) and "TriviaQA: A Challenging Glue for Evaluating Question Answering Models" (really
*TriviaQA: A Large Scale Distantly Supervised Challenge Dataset for Reading Comprehension*). A reader
skimming that reference list would recognise the datasets and not notice the citations are wrong.

This is consistent in direction with OpenScholar's Table 3 (GPT-4o citing non-existent papers 78.7% of the
time on CS, 94.8% on biology) and sharper here, as expected from a 3B model.

**What the 100% does and does not mean.** It means every cited paper exists with a matching title and at
least one matching author, checked by string match against Semantic Scholar, arXiv or OpenAlex — not by a
model. It does **not** mean the citing sentences are correct; that is the separate grounding rate below. It
is also easy to achieve by construction: the synthesizer may only use citation keys it was handed, so the
interesting question is whether that constraint holds under pressure, and here it did.

### Claim grounding: the verifier works, but by deletion

| Topic | Claims before → after | Grounding before → after | Repair rounds |
|---|---|---|---|
| time-aware graph retrieval | 10 → **8** | 0.800 → **1.000** | 1 |
| memory-efficient training | 6 → **5** | 0.833 → **1.000** | 1 |

The rate reaches 1.0, but the claim count **drops**: the repair loop removed 2 sentences from one review and
1 from the other. So the honest statement is that the verifier found and removed every ungrounded claim it
could detect, not that it made the reviews more accurate at constant length. A grounding rate that improves
by deletion is a weaker guarantee than one that improves by correction, and reporting the rate without the
claim count would have hidden that. With `no_verifier` the ungrounded sentences simply remain in the
review, which is the point of the ablation.

### The falsifier: mechanism works, gap quality is the bottleneck

| Condition | Gaps | Verdicts | Counter-queries per gap | New papers read per gap |
|---|---|---|---|---|
| `full` | 4 (2 per topic) | **4 refuted, 0 supported, 0 partially addressed** | 5 | 6 |
| `no_falsifier` | 4 | none assigned | 0 | 0 |

The mechanism does what it is supposed to: it wrote 5 targeted counter-queries per gap, read 6 papers per
gap that the main retriever had never returned, and quoted an evidence span for each verdict. But it
refuted **100%** of gaps, and that is not a finding about the literature. Two reasons, both visible in the
output:

1. **A 3B model writes gaps that are too vague to survive.** For example "the lack of transparent reasoning
   process in multi-hop news question answering systems makes it difficult to evaluate their performance"
   is a restated limitation, not a specific claim, and almost any paper can be argued to address it.
2. **The assessor is permissive.** It accepted a 2018 commonsense-QA paper as addressing a claim about
   tree-structured news QA.

So the useful reading is: **the falsifier is a working mechanism whose output is only as good as the gap
statements fed to it**, and with a small model those statements are not specific enough to falsify
meaningfully. Whether a larger model produces falsifiable gaps is untested here. This is exactly why
`results/gap_quality_labelling_template.csv` ships empty — a verdict distribution of 4/4 refuted tells you
nothing without a human judging whether the gaps were worth proposing.

### Local open models can drive the pipeline, once the output handling is right

| Condition | Structured calls | Needed a retry | Failed after retries |
|---|---|---|---|
| time-aware / `full` | 46 | 2 (4.3%) | **0** |
| time-aware / `no_falsifier` | 27 | 3 (11.1%) | **0** |
| time-aware / `no_verifier` | 26 | 2 (7.7%) | **0** |
| memory-efficient / `full` | 38 | 0 (0.0%) | **0** |
| memory-efficient / `no_falsifier` | 20 | 0 (0.0%) | **0** |
| memory-efficient / `no_verifier` | 25 | 0 (0.0%) | **0** |

**182 schema-constrained calls to a 3-billion-parameter model, 7 retries, zero unrecoverable failures.**
That took six specific repairs, each found by running against the real thing and each covered by a test:
a reply skeleton in the prompt, schema-echo detection, envelope coercion, closing unterminated JSON,
trimming over-long bounded fields, and preferring the outermost bracket when JSON is embedded in prose.
Before them, the same model failed hard at three separate stages. The principle throughout was **repair
shape, never content**: every repair is rejected unless the result still validates against the schema.

### Semantic Scholar was unusable without a key

Every run recorded 4–9 API failures, all HTTP 429 from the unauthenticated Semantic Scholar endpoint
(`api_status` in each run summary). The circuit breaker skipped it after three consecutive failures and the
runs completed on arXiv and OpenAlex. So **these results reflect two of the three intended sources**, and
the retrieved paper sets are correspondingly smaller than the design allows.

<!-- BEGIN GENERATED TABLES -->

The tables below are inserted verbatim from `results/` by `scripts/render_readme.py`; none of these numbers is typed by hand.

### Per run

| topic                                                        | condition    | mode         |   n_papers_read |   n_gaps |   n_citations |   citation_existence_before |   citation_existence_after |   n_claims |   claim_grounding_before |   claim_grounding_after |   repair_rounds |
|:-------------------------------------------------------------|:-------------|:-------------|----------------:|---------:|--------------:|----------------------------:|---------------------------:|-----------:|-------------------------:|------------------------:|----------------:|
| memory-efficient-training-of-transformers-for-long-document- | full         | multi_agent  |               6 |        2 |             6 |                      1      |                          1 |          6 |                   0.8333 |                       1 |               1 |
| memory-efficient-training-of-transformers-for-long-document- | no_falsifier | multi_agent  |               6 |        2 |             6 |                      1      |                          1 |          6 |                   0.8333 |                       1 |               1 |
| memory-efficient-training-of-transformers-for-long-document- | no_verifier  | multi_agent  |               6 |        2 |             6 |                      1      |                        nan |        nan |                 nan      |                     nan |               0 |
| memory-efficient-training-of-transformers-for-long-document- | single_agent | single_agent |             nan |      nan |             7 |                      0      |                        nan |        nan |                 nan      |                     nan |             nan |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | full         | multi_agent  |               6 |        2 |             6 |                      1      |                          1 |         10 |                   0.8    |                       1 |               1 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | no_falsifier | multi_agent  |               6 |        2 |             6 |                      1      |                          1 |          8 |                   0.875  |                       1 |               1 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | no_verifier  | multi_agent  |               6 |        2 |             6 |                      1      |                        nan |        nan |                 nan      |                     nan |               0 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | single_agent | single_agent |             nan |      nan |             7 |                      0.1429 |                        nan |        nan |                 nan      |                     nan |             nan |

### Falsifier verdicts (condition `full`)

| verdict   |   n_gaps |
|:----------|---------:|
| refuted   |        4 |

`results/gap_quality_labelling_template.csv` holds one row per proposed gap with empty columns for a human labeller. It is deliberately **not** filled in: gap quality is not scored here by an LLM.


### Schema reliability of the local model, and API failures

From `results/schema_reliability.csv`. A retry means the model's JSON failed validation and was re-asked with the error; a failure means it still failed after the retry limit, in which case the step is recorded in the trace and the run continues.

| topic                                                        | condition    | model       |   n_structured_calls |   n_needed_a_retry |   retry_rate |   n_failed_after_retries |   failure_rate |   n_papers_with_no_text |   n_api_failures |
|:-------------------------------------------------------------|:-------------|:------------|---------------------:|-------------------:|-------------:|-------------------------:|---------------:|------------------------:|-----------------:|
| memory-efficient-training-of-transformers-for-long-document- | full         | llama3.2:3b |                   38 |                  0 |       0      |                        0 |              0 |                       1 |                9 |
| memory-efficient-training-of-transformers-for-long-document- | no_falsifier | llama3.2:3b |                   20 |                  0 |       0      |                        0 |              0 |                       1 |                4 |
| memory-efficient-training-of-transformers-for-long-document- | no_verifier  | llama3.2:3b |                   25 |                  0 |       0      |                        0 |              0 |                       1 |                8 |
| memory-efficient-training-of-transformers-for-long-document- | single_agent |             |                    0 |                  0 |     nan      |                        0 |            nan |                       0 |                4 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | full         | llama3.2:3b |                   46 |                  2 |       0.0435 |                        0 |              0 |                       0 |                6 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | no_falsifier | llama3.2:3b |                   27 |                  3 |       0.1111 |                        0 |              0 |                       0 |                4 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | no_verifier  | llama3.2:3b |                   26 |                  2 |       0.0769 |                        0 |              0 |                       0 |                4 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | single_agent |             |                    0 |                  0 |     nan      |                        0 |            nan |                       0 |                4 |

### Totals the prose quotes

From `results/derived_values.csv`.

|   multiagent_citations_total |   multiagent_citations_verified_total |   single_agent_citations_total |   single_agent_citations_verified_total |   structured_calls_total |   retries_total |   unrecoverable_failures_total |   api_failures_min |   api_failures_max |   gaps_in_full_condition |   gaps_refuted_in_full |
|-----------------------------:|--------------------------------------:|-------------------------------:|----------------------------------------:|-------------------------:|----------------:|-------------------------------:|-------------------:|-------------------:|-------------------------:|-----------------------:|
|                           12 |                                    12 |                             14 |                                       1 |                      182 |               7 |                              0 |                  4 |                  9 |                        4 |                      4 |

### Ablations

| topic                                                        |   ('citation_existence_after', 'full') |   ('citation_existence_after', 'no_falsifier') |   ('citation_existence_before', 'full') |   ('citation_existence_before', 'no_falsifier') |   ('citation_existence_before', 'no_verifier') |   ('citation_existence_before', 'single_agent') |   ('claim_grounding_after', 'full') |   ('claim_grounding_after', 'no_falsifier') |   ('claim_grounding_before', 'full') |   ('claim_grounding_before', 'no_falsifier') |   ('n_gaps', 'full') |   ('n_gaps', 'no_falsifier') |   ('n_gaps', 'no_verifier') |
|:-------------------------------------------------------------|---------------------------------------:|-----------------------------------------------:|----------------------------------------:|------------------------------------------------:|-----------------------------------------------:|------------------------------------------------:|------------------------------------:|--------------------------------------------:|-------------------------------------:|---------------------------------------------:|---------------------:|-----------------------------:|----------------------------:|
| memory-efficient-training-of-transformers-for-long-document- |                                      1 |                                              1 |                                       1 |                                               1 |                                              1 |                                          0      |                                   1 |                                           1 |                               0.8333 |                                       0.8333 |                    2 |                            2 |                           2 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho |                                      1 |                                              1 |                                       1 |                                               1 |                                              1 |                                          0.1429 |                                   1 |                                           1 |                               0.8    |                                       0.875  |                    2 |                            2 |                           2 |


<!-- END GENERATED TABLES -->

## Limitations

- **The core idea is not novel, and the README says so.** SGHA (arXiv, Aug 2026) already pairs gap
  discovery with a counter-evidence skeptic on a local 9B model. Only three things here are not in it:
  the counter-search is **external** (SGHA's skeptic issues no query), the falsifier is **ablated**, and
  citation existence is checked against API records with the verifier switched off as the control. If a
  reader takes one caveat from this project, it should be this one.
- **Gap quality is not measured.** The templates
  (`results/gap_quality_labelling_template.csv`, `results/claims_for_manual_labelling.csv`, and one per
  model under `results/model_*/`) ship with empty `human_*` columns and a test asserts they stay empty.
  Nothing here says the proposed gaps are *good* gaps — only whether the falsifier changes which ones survive.
- **A vague gap is trivially refutable.** In the validation run every gap came back `refuted`, partly
  because a small model writes gaps like "the lack of transparent reasoning makes evaluation difficult",
  which almost any paper can be argued to address. Verdict distributions must therefore be read together
  with the model used and with a human's judgement of whether the gaps were specific enough to falsify.
  The falsifier's assessor is also permissive: it accepted a 2018 commonsense-QA paper as addressing a
  claim about tree-structured news QA.
- **Citation existence is a weaker guarantee than it sounds.** It means a paper with that title and an
  overlapping author exists in Semantic Scholar, arXiv or OpenAlex. It does **not** mean the citing
  sentence is supported; that is the separate grounding rate. Nor does it catch a real paper cited for a
  claim it does not make, beyond what the grounding check finds.
- **Grounding rates from the LLM-judge backend are self-assessment.** With `grounding_backend: llm` the
  same family of model that wrote the sentence also judges it. The NLI backend
  (`cross-encoder/nli-deberta-v3-base`) is the default for that reason, and any LLM-judged number is
  labelled as such. Only the first, 3B evaluation used the LLM judge; the 8B and 14B runs use NLI, which
  is why their grounding rates are lower and are the ones to quote.
- **"Supported" gaps include untested ones.** A gap is labelled supported when the counter-search finds no
  paper that addresses it, including when it reads no paper at all. Those cases are counted separately in
  `results/models/model_comparison.csv` and should be treated as untested.
- **A query-builder bug cost arXiv results in some runs.** When a generated query contains the word "and",
  the arXiv query becomes `all:AND`, which arXiv rejects with HTTP 400; after three such failures the circuit
  breaker disables arXiv for that run. It was found after the 8B and 14B runs and is left unfixed so the
  code matches the reported results.
- **Five topics, one run each.** The larger-model comparison covers 2 topics with ablations and 3
  coverage topics, with one run each; differences between the 8B and 14B models are descriptive, not tested.
- **Semantic Scholar is effectively unavailable without a key.** The unauthenticated endpoint returned
  HTTP 429 throughout this work, so most runs retrieved from arXiv and OpenAlex only. `api_status` in each
  run summary records which sources answered, and the coverage metric should be read knowing a major
  source was often missing.
- **Retrieval coverage against published surveys is not measured.** It needs a human to supply each
  survey's reference list (`scripts/survey_coverage.py` reads one and exits cleanly if absent). No such
  list is committed, because the reference lists are other authors' content.
- **Full text is best-effort.** Only arXiv HTML is parsed; a paywalled or PDF-only paper falls back to its
  abstract, and papers with neither are counted in `n_papers_without_text`. Extraction quality therefore
  varies systematically with how open a paper is, which biases what the coverage matrix can see.
- **One topic set, few papers per topic.** `top_k_papers` is 25 by default and far lower in the validation
  run. Coverage matrices over a couple of dozen abstracts support only weak claims about what a field has
  and has not studied.
- **No multi-seed variance.** LLM calls run at temperature 0 and are cached, so a run is reproducible, but
  the variance across seeds or across models is not characterised.

## References

See [`literature/references.bib`](literature/references.bib),
[`literature/literature_notes.md`](literature/literature_notes.md),
[`literature/gap_analysis.md`](literature/gap_analysis.md) and
[`literature/verification_log.md`](literature/verification_log.md).

Two numbers widely repeated from secondary sources that we checked and do **not** propagate: OpenScholar's
abstract says GPT-4o fabricates "78–90%" of citations, but its own Table 3 reports 78.7% (CS) and 94.8%
(Bio); and its "zero hallucination" result is a non-existent-**title** rate, not a claim that its citations
support the sentences they are attached to (on citation F1 it trails PaperQA2 on 3 of 4 subsets).
