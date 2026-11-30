# Example outputs

> # ⚠ Everything in this directory is machine-generated and **not verified by a human**
>
> These are worked examples of what the pipeline produces, included so the output format and the system's
> behaviour can be inspected without running it. **No person has checked their claims, their citations, or
> their proposed research gaps.** Do not cite them, and do not treat a gap labelled "supported" as an
> actual research opportunity — that label means only that the falsifier's counter-searches found nothing,
> with the queries and the papers it read listed alongside.

Each subdirectory is one completed run, exported by `scripts/export_example.py`, and contains:

| File | What it is |
|---|---|
| `review.md` | the drafted review after the verifier's repair loop, with inline citation keys |
| `references.bib` | BibTeX built **only** from metadata the APIs returned, never from the model |
| `comparison_table.csv` | the cross-paper table, built from extractions with no LLM involved |
| `gaps.md` / `gaps.json` | candidate gaps with the falsifier's verdict, counter-queries and the papers it read |
| `coverage_matrix.json` | the task × method × dataset × domain counts the gaps were derived from |
| `verification_before.json` / `verification_after.json` | citation existence and claim grounding before and after repair |
| `trace.json` | every agent step: inputs, outputs, model, duration, retries, schema failures |

## How to read these critically

- **A citation being "verified" means the paper exists**, by title and author match against a Semantic
  Scholar / arXiv / OpenAlex record. It does **not** mean the sentence citing it is correct; that is what the
  separate claim-grounding rate measures, and it is well below 100%.
- **The `trace.json` is the point.** Any sentence in `review.md` can be traced to the steps that produced
  it, including which text source the reader used for each paper (full text, abstract, or nothing) and
  whether the model needed retries to produce valid output.
- **Papers with no retrievable abstract contribute nothing** to the coverage matrix. The run summary reports
  `n_papers_without_text` for exactly this reason: a gap can look real merely because the relevant papers
  had no text available.
- **The topics are this collection's own Projects 1 and 2**, chosen because a human (the author of those
  projects) did the same literature review by hand and can compare. That comparison is not included here
  and has not been done.
