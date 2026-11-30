# Results

## Per run

| topic                                                        | condition    | mode         |   n_papers_read |   n_gaps |   n_citations |   citation_existence_before |   citation_existence_after |   n_claims |   claim_grounding_before |   claim_grounding_after |   repair_rounds |
|:-------------------------------------------------------------|:-------------|:-------------|----------------:|---------:|--------------:|----------------------------:|---------------------------:|-----------:|-------------------------:|------------------------:|----------------:|
| hallucination-detection-and-mitigation-in-large-language-mod | full         | multi_agent  |              25 |        6 |            25 |                           1 |                          1 |         29 |                   0.5172 |                  0.7391 |               2 |
| memory-efficient-training-of-transformers-for-long-document- | full         | multi_agent  |              25 |        6 |            24 |                           1 |                          1 |         27 |                   0.5556 |                  0.7407 |               2 |
| memory-efficient-training-of-transformers-for-long-document- | no_falsifier | multi_agent  |              25 |        6 |            24 |                           1 |                          1 |         27 |                   0.5556 |                  0.7407 |               2 |
| memory-efficient-training-of-transformers-for-long-document- | no_verifier  | multi_agent  |              25 |        6 |            24 |                           1 |                        nan |        nan |                 nan      |                nan      |               0 |
| memory-efficient-training-of-transformers-for-long-document- | single_agent | single_agent |             nan |      nan |             0 |                         nan |                        nan |        nan |                 nan      |                nan      |             nan |
| parameter-efficient-fine-tuning-of-large-language-models     | full         | multi_agent  |              25 |        6 |            23 |                           1 |                          1 |         34 |                   0.4118 |                  0.6    |               2 |
| retrieval-augmented-generation-for-knowledge-intensive-nlp   | full         | multi_agent  |              25 |        6 |            19 |                           1 |                          1 |          9 |                   0.4444 |                  1      |               1 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | full         | multi_agent  |              25 |        6 |            14 |                           1 |                          1 |         26 |                   0.5769 |                  0.7391 |               2 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | no_falsifier | multi_agent  |              25 |        6 |            14 |                           1 |                          1 |         26 |                   0.5769 |                  0.7391 |               2 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | no_verifier  | multi_agent  |              25 |        6 |            14 |                           1 |                        nan |        nan |                 nan      |                nan      |               0 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | single_agent | single_agent |             nan |      nan |             0 |                         nan |                        nan |        nan |                 nan      |                nan      |             nan |

## Falsifier verdicts (condition `full`)

| verdict             |   n_gaps |
|:--------------------|---------:|
| partially addressed |        1 |
| refuted             |       13 |
| supported           |       16 |

`results/gap_quality_labelling_template.csv` holds one row per proposed gap with empty columns for a human labeller. It is deliberately **not** filled in: gap quality is not scored here by an LLM.


## Schema reliability of the local model, and API failures

From `results/schema_reliability.csv`. A retry means the model's JSON failed validation and was re-asked with the error; a failure means it still failed after the retry limit, in which case the step is recorded in the trace and the run continues.

| topic                                                        | condition    | model     |   n_structured_calls |   n_needed_a_retry |   retry_rate |   n_failed_after_retries |   failure_rate |   n_papers_with_no_text |   n_api_failures |
|:-------------------------------------------------------------|:-------------|:----------|---------------------:|-------------------:|-------------:|-------------------------:|---------------:|------------------------:|-----------------:|
| hallucination-detection-and-mitigation-in-large-language-mod | full         | qwen3:14b |                   80 |                  0 |            0 |                        0 |              0 |                       0 |                9 |
| memory-efficient-training-of-transformers-for-long-document- | full         | qwen3:14b |                   86 |                  0 |            0 |                        0 |              0 |                       1 |               16 |
| memory-efficient-training-of-transformers-for-long-document- | no_falsifier | qwen3:14b |                   31 |                  0 |            0 |                        0 |              0 |                       1 |               12 |
| memory-efficient-training-of-transformers-for-long-document- | no_verifier  | qwen3:14b |                   69 |                  0 |            0 |                        0 |              0 |                       1 |                9 |
| memory-efficient-training-of-transformers-for-long-document- | single_agent | qwen3:14b |                    0 |                  0 |          nan |                        0 |            nan |                       0 |                0 |
| parameter-efficient-fine-tuning-of-large-language-models     | full         | qwen3:14b |                   88 |                  0 |            0 |                        0 |              0 |                       0 |               13 |
| retrieval-augmented-generation-for-knowledge-intensive-nlp   | full         | qwen3:14b |                   72 |                  0 |            0 |                        0 |              0 |                       0 |               13 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | full         | qwen3:14b |                   87 |                  0 |            0 |                        0 |              0 |                       6 |                4 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | no_falsifier | qwen3:14b |                   26 |                  0 |            0 |                        0 |              0 |                       6 |                4 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | no_verifier  | qwen3:14b |                   74 |                  0 |            0 |                        0 |              0 |                       6 |                4 |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho | single_agent | qwen3:14b |                    0 |                  0 |          nan |                        0 |            nan |                       0 |                0 |

## Totals the prose quotes

From `results/derived_values.csv`.

|   multiagent_citations_total |   multiagent_citations_verified_total |   single_agent_citations_total |   single_agent_citations_verified_total |   structured_calls_total |   retries_total |   unrecoverable_failures_total |   api_failures_min |   api_failures_max |   gaps_in_full_condition |   gaps_refuted_in_full |
|-----------------------------:|--------------------------------------:|-------------------------------:|----------------------------------------:|-------------------------:|----------------:|-------------------------------:|-------------------:|-------------------:|-------------------------:|-----------------------:|
|                          105 |                                   105 |                              0 |                                       0 |                      613 |               0 |                              0 |                  0 |                 16 |                       30 |                     13 |

## Ablations

| topic                                                        |   ('citation_existence_after', 'full') |   ('citation_existence_after', 'no_falsifier') |   ('citation_existence_before', 'full') |   ('citation_existence_before', 'no_falsifier') |   ('citation_existence_before', 'no_verifier') |   ('claim_grounding_after', 'full') |   ('claim_grounding_after', 'no_falsifier') |   ('claim_grounding_before', 'full') |   ('claim_grounding_before', 'no_falsifier') |   ('n_gaps', 'full') |   ('n_gaps', 'no_falsifier') |   ('n_gaps', 'no_verifier') |
|:-------------------------------------------------------------|---------------------------------------:|-----------------------------------------------:|----------------------------------------:|------------------------------------------------:|-----------------------------------------------:|------------------------------------:|--------------------------------------------:|-------------------------------------:|---------------------------------------------:|---------------------:|-----------------------------:|----------------------------:|
| hallucination-detection-and-mitigation-in-large-language-mod |                                      1 |                                            nan |                                       1 |                                             nan |                                            nan |                              0.7391 |                                    nan      |                               0.5172 |                                     nan      |                    6 |                          nan |                         nan |
| memory-efficient-training-of-transformers-for-long-document- |                                      1 |                                              1 |                                       1 |                                               1 |                                              1 |                              0.7407 |                                      0.7407 |                               0.5556 |                                       0.5556 |                    6 |                            6 |                           6 |
| parameter-efficient-fine-tuning-of-large-language-models     |                                      1 |                                            nan |                                       1 |                                             nan |                                            nan |                              0.6    |                                    nan      |                               0.4118 |                                     nan      |                    6 |                          nan |                         nan |
| retrieval-augmented-generation-for-knowledge-intensive-nlp   |                                      1 |                                            nan |                                       1 |                                             nan |                                            nan |                              1      |                                    nan      |                               0.4444 |                                     nan      |                    6 |                          nan |                         nan |
| time-aware-graph-retrieval-augmented-generation-for-multi-ho |                                      1 |                                              1 |                                       1 |                                               1 |                                              1 |                              0.7391 |                                      0.7391 |                               0.5769 |                                       0.5769 |                    6 |                            6 |                           6 |
