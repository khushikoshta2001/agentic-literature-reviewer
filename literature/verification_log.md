# Verification log

Every entry in `references.bib` was looked up on 2026-11-28 through public APIs so its venue and
authors can be audited: OpenReview (`api2.openreview.net`), Crossref (`api.crossref.org`) and the
arXiv API (`export.arxiv.org`).

DBLP could not be used (`dblp.org` and its mirrors served a bot challenge) and the Semantic Scholar
API returned HTTP 429 without a key. arXiv throttled the title queries heavily, so this pass took
about 80 minutes for 40 titles.

A blank cell means that source returned no match for the title query, not that the paper does not
exist; the entries where every automated source came back empty are listed below the table with how
they were resolved instead.

| Title (query) | OpenReview venue | Crossref container / year / DOI | arXiv id, date, comment |
|---|---|---|---|
| Language agents achieve superhuman synthesis of scientific knowledge | CoRR 2024 | - | 2409.13740v2 2024-09-10 |
| OpenScholar: Synthesizing Scientific Literature with Retrieval-augmented LMs | CoRR 2024 | - | - |
| Assisting in Writing Wikipedia-like Articles From Scratch with Large Language Models | CoRR 2024; NAACL-HLT 2024 | Proceedings of the 2024 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers) (2024) 10.18653/v1/2024.naacl-long.347 | - |
| AutoSurvey: Large Language Models Can Automatically Write Surveys | CoRR 2024; NeurIPS 2024; NeurIPS 2024 poster | Advances in Neural Information Processing Systems 37 (2024) 10.52202/079017-3655 | 2406.10252v2 2024-06-10 |
| LitLLM: A Toolkit for Scientific Literature Review | - | - | - |
| SGHA: Evidence-Grounded Research Problem Discovery with Local Language Models | - | - | 2608.17501v1 2026-08-18 — Link to Code and artifacts: https://github.com/SarveshVGharat/structural-gap-hyp |
| Autonomous Research Agents: A Survey of AI Scientists and the Verification Gap | CoRR 2026 | - | - |
| Fact or Fiction: Verifying Scientific Claims | - | Proceedings of the 2020 Conference on Empirical Methods in Natural Language Processing (EMNLP) (2020) 10.18653/v1/2020.emnlp-main.609 | 2004.14974v6 2020-04-30 — EMNLP 2020. GitHub: https://github.com/allenai/scifact. Leaderboard and demo: ht |
| SciFact-Open: Towards open-domain scientific claim verification | - | Findings of the Association for Computational Linguistics: EMNLP 2022 (2022) 10.18653/v1/2022.findings-emnlp.347 | - |
| Generating Scientific Claims for Zero-Shot Scientific Fact Checking | - | Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) (2022) 10.18653/v1/2022.acl-long.175 | - |
| MultiVerS: Improving scientific claim verification with weak supervision and full-document context | - | Findings of the Association for Computational Linguistics: NAACL 2022 (2022) 10.18653/v1/2022.findings-naacl.6 | - |
| A large-scale dataset for argument quality ranking | - | - | - |
| Automatic Related Work Generation: A Meta Study | CoRR 2022 | - | - |
| Can Large Language Models Provide Useful Feedback on Research Papers? A Large-Scale Empirical Analysis | CoRR 2023; NEJM AI | NEJM AI (2024) 10.1056/aioa2400196 | - |
| The AI Scientist: Towards Fully Automated Open-Ended Scientific Discovery | CoRR 2024 | - | 2408.06292v3 2024-08-12 |
| ResearchAgent: Iterative Research Idea Generation over Scientific Literature with Large Language Model Agents | ACL ARR 2024 April Submission; ACL ARR 2024 August Submission; ACL ARR 2024 June Submission; ACL ARR 2024 October Submission; CoRR 2024; NAACL (Long Papers) 2025 | Proceedings of the 2025 Conference of the Nations of the Americas Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers) (2025) 10.18653/v1/2025.naacl-long.342 | - |
| Can LLMs Generate Novel Research Ideas? A Large-Scale Human Study with 100+ NLP Researchers | CoRR 2024; ICLR 2025 Poster | - | 2409.04109v1 2024-09-06 — main paper is 20 pages |
| Scideator: Human-LLM Scientific Idea Generation Grounded in Research-Paper Facet Recombination | CoRR 2024 | - | - |
| Hypothesis Generation with Large Language Models | ACL ARR 2024 June Submission; EMNLP 2024 Workshop for NLP for Science | - | 2404.04326v3 2024-04-05 — 28 pages, 6 figures, code link: https://github.com/ChicagoHAI/hypothesis_generat |
| S2ORC: The Semantic Scholar Open Research Corpus | - | Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics (2020) 10.18653/v1/2020.acl-main.447 | 1911.02782v3 2019-11-07 — ACL 2020 |
| Semantic Scholar Academic Graph API | - | - | - |
| Construction of the Literature Graph in Semantic Scholar | - | - | 1805.02262v1 2018-05-06 — To appear in NAACL 2018 industry track |
| OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts | - | - | 2205.01833v2 2022-05-04 — Submitted to the 26th International Conference on Science, Technology and Innova |
| A Survey on Hallucination in Large Language Models | - | - | - |
| Evaluating Verifiability in Generative Search Engines | EMNLP 2023 Findings | Findings of the Association for Computational Linguistics: EMNLP 2023 (2023) 10.18653/v1/2023.findings-emnlp.467 | 2304.09848v2 2023-04-19 — 25 pages, 12 figures; to appear in Findings of EMNLP 2023 |
| Enabling Large Language Models to Generate Text with Citations | EMNLP 2023; EMNLP 2023 Main | Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing (2023) 10.18653/v1/2023.emnlp-main.398 | 2305.14627v2 2023-05-24 — Accepted by EMNLP 2023. Code and data are available at https://github.com/prince |
| Attributed Question Answering: Evaluation and Modeling for Attributed Large Language Models | - | - | 2212.08037v2 2022-12-15 |
| Measuring Attribution in Natural Language Generation Models | Comput. Linguistics 2023 | Computational Linguistics (2023) 10.1162/coli_a_00490 | 2112.12870v2 2021-12-23 |
| A Broad-Coverage Challenge Corpus for Sentence Understanding through Inference | - | Proceedings of the 2018 Conference of the North American Chapter of           the Association for Computational Linguistics: Human Language           Technologies, Volume 1 (Long Papers) (2018) 10.18653/v1/n18-1101 | 1704.05426v4 2017-04-18 — 10 pages, 1 figures, 5 tables. v2 corrects a misreported accuracy number for the |
| Adversarial NLI: A New Benchmark for Natural Language Understanding | - | Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics (2020) 10.18653/v1/2020.acl-main.441 | 1910.14599v2 2019-10-31 — ACL 2020 |
| DeBERTa: Decoding-enhanced BERT with Disentangled Attention | - | - | 2006.03654v6 2020-06-05 — 20 pages,5 figures, 13 tables. In v2, we scale up DeBERTa to 1.5B parameters and |
| Dense X Retrieval: What Retrieval Granularity Should We Use | CoRR 2023; EMNLP 2024 | Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing (2024) 10.18653/v1/2024.emnlp-main.845 | 2312.06648v3 2023-12-11 |
| Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection | ICLR 2024 oral | - | 2310.11511v1 2023-10-17 — 30 pages, 2 figures, 12 tables |
| Chain-of-Verification Reduces Hallucination in Large Language Models | ICLR 2024 R2-FM Workshop Poster; Submitted to ICLR 2024 | Findings of the Association for Computational Linguistics ACL 2024 (2024) 10.18653/v1/2024.findings-acl.212 | 2309.11495v2 2023-09-20 |
| FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation | EMNLP 2023; EMNLP 2023 Main; Instruction Workshop @ NeurIPS 2023 | Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing (2023) 10.18653/v1/2023.emnlp-main.741 | 2305.14251v2 2023-05-23 — 25 pages; 7 figures. Published as a main conference paper at EMNLP 2023. Code av |
| Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena | CoRR 2023; NeurIPS 2023; NeurIPS 2023 Datasets and Benchmarks Poster | Advances in Neural Information Processing Systems 36 (2023) 10.52202/075280-2020 | 2306.05685v4 2023-06-09 — NeurIPS 2023 Datasets and Benchmarks Track |
| ReAct: Synergizing Reasoning and Acting in Language Models | - | - | 2210.03629v3 2022-10-06 — v3 is the ICLR camera ready version with some typos fixed. Project site with cod |
| Toolformer: Language Models Can Teach Themselves to Use Tools | NeurIPS 2023; NeurIPS 2023 oral | Advances in Neural Information Processing Systems 36 (2023) 10.52202/075280-2997 | 2302.04761v1 2023-02-09 |
| Reflexion: Language Agents with Verbal Reinforcement Learning | NeurIPS 2023 poster | Advances in Neural Information Processing Systems 36 (2023) 10.52202/075280-0377 | 2303.11366v4 2023-03-20 — v4 contains a few additional experiments |

## Entries resolved outside the automated pass

- **LitLLM** (`agarwal2024litllm`): the title query matched nothing in any source. Resolved by
  fetching arXiv id `2402.01788` directly, which confirms the title and authors (Agarwal, Sahu, Puri,
  Laradji et al.) and has an empty `journal_ref`, so it is cited as a preprint.
- **Hallucination survey** (`huang2025hallucination`): resolved by arXiv id `2311.05232`, whose
  comments field reads "Accepted by ACM Transactions on Information Systems (TOIS)". Cited as that
  journal, with the comments field noted as the evidence.
- **PaperQA2** (`skarlinski2024paperqa2`) and **OpenScholar** (`asai2024openscholar`): neither arXiv
  page carries a `journal_ref`, and Crossref returned nothing, so both are cited as preprints. A
  secondary source refers to a Nature version of OpenScholar; we could not confirm it and do not
  cite it.
- **SGHA** (`gharat2026sgha`) and the **research-agent survey** (`ding2026autonomous`): arXiv only,
  no venue in any source. Cited as preprints. SGHA's comments field gives only a code link.
- Two titles from the initial list were dropped rather than cited: "Semantic Scholar Academic Graph
  API" (a service, not a paper — the S2 literature-graph paper `ammar2018literaturegraph` is cited
  instead) and "A large-scale dataset for argument quality ranking" (not relevant to this project).
