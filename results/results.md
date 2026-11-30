# Results

## Per run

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

## Falsifier verdicts (condition `full`)

| verdict   |   n_gaps |
|:----------|---------:|
| refuted   |        4 |

`results/gap_quality_labelling_template.csv` holds one row per proposed gap with empty columns for a human labeller. It is deliberately **not** filled in: gap quality is not scored here by an LLM.


## Schema reliability of the local model, and API failures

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

## Totals the prose quotes

From `results/derived_values.csv`.

|   multiagent_citations_total |   multiagent_citations_verified_total |   single_agent_citations_total |   single_agent_citations_verified_total |   structured_calls_total |   retries_total |   unrecoverable_failures_total |   api_failures_min |   api_failures_max |   gaps_in_full_condition |   gaps_refuted_in_full |
|-----------------------------:|--------------------------------------:|-------------------------------:|----------------------------------------:|-------------------------:|----------------:|-------------------------------:|-------------------:|-------------------:|-------------------------:|-----------------------:|
|                           12 |                                    12 |                             14 |                                       1 |                      182 |               7 |                              0 |                  4 |                  9 |                        4 |                      4 |

## Ablations

| topic                                                        |   ('citation_existence_after', 'full') |   ('citation_existence_after', 'no_falsifier') |   ('citation_existence_before', 'full') |   ('citation_existence_before', 'no_falsifier') |   ('citation_existence_before', 'no_verifier') |   ('citation_existence_before', 'single_agent') |   ('claim_grounding_after', 'full') |   ('claim_grounding_after', 'no_falsifier') |   ('claim_grounding_before', 'full') |   ('claim_grounding_before', 'no_falsifier') |   ('n_gaps', 'full') |   ('n_gaps', 'no_falsifier') |   ('n_gaps', 'no_verifier') |
|:-------------------------------------------------------------|---------------------------------------:|-----------------------------------------------:|----------------------------------------:|------------------------------------------------:|-----------------------------------------------:|------------------------------------------------:|------------------------------------:|--------------------------------------------:|-------------------------------------:|---------------------------------------------:|---------------------:|-----------------------------:|----------------------------:|
| memory-efficient-training-of-transformers-for-long-document- |                                      1 |                                              1 |                                       1 |                                               1 |                                              1 |                                          0      |                                   1 |                                           1 |                               0.8333 |                                       0.8333 |                    2 |                            2 |                           2 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho |                                      1 |                                              1 |                                       1 |                                               1 |                                              1 |                                          0.1429 |                                   1 |                                           1 |                               0.8    |                                       0.875  |                    2 |                            2 |                           2 |
