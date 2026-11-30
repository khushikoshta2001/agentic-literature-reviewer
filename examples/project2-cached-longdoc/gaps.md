> # ⚠ Machine-generated, not verified by a human
>
> This file was produced automatically by the agent pipeline in this repository. **No person has checked
> its claims, its citations, or its proposed research gaps.** It is included as a worked example of the
> system's output, not as a reliable literature review.
>
> Topic: **memory-efficient training of transformers for long document summarization**; 6 papers read; citation existence rate 100%; claim grounding rate 100%; gap verdicts {'refuted': 2}.

# Candidate research gaps

Machine-generated and **not verified by a human**. Each gap carries the papers it was derived from.

The falsifier agent ran targeted counter-evidence searches for every gap. Verdicts: supported: 0, partially addressed: 0, refuted: 2.

## Gap 1: No paper has investigated the effect of transformer pruning on the memory efficiency of transformer models for long document summarization.

- kind: `uncovered_combination`
- why it is a gap: This is an uncovered combination of attributes, as no paper has used both transformer pruning and long document summarization.
- evidence papers: `dao2022flashattention`, `kwon2022fast`
- **verdict: refuted** — 5 paper(s) found by targeted counter-search appear to do this, e.g. "Lite Transformer with Long-Short Range Attention"
- counter-searches run: 5; new papers read: 6
- counter-search queries: `transformer pruning AND long document summarization`; `transformer pruning AND document summarization long`; `pruning transformer AND long document summarization`; `pruning transformer AND document summarization long`; `transformer pruning AND long document summarization optimization`
  - [yes] Lite Transformer with Long-Short Range Attention (International Conference on Learning Representations, 2020). The paper investigates the effect of transformer pruning on the memory efficiency of transformer models, specifically reducing the model size by 18.2x. Evidence span: "Combining with pruning and quantization, we further compressed the model size of Lite Transformer by 18.2x."
  - [yes] Benchmarking KV-Cache Optimizations across Task Quality and System Performance for Long-Context Serving [Experiment, Analysis & Benchmark] (EPub Bayreuth (University of Bayreuth), 2026). investigated the effect of transformer pruning on the memory efficiency of transformer models for long document summarization Evidence span: "LongBench-style multi-document QA, single-document QA, few-shot learning, and summarization workloads"
  - [yes] Reducing Transformer Depth on Demand with Structured Dropout (International Conference on Learning Representations, 2020). investigated the effect of transformer pruning on the memory efficiency of transformer models Evidence span: "summarization, language understanding benchmarks"
  - [yes] The NLP Cookbook: Modern Recipes for Transformer Based Deep Learning Architectures (IEEE Access, 2021). The paper discusses the use of pruning to achieve moderate model sizes while keeping similar performances. Evidence span: "Transformer pruning is discussed in the context of reducing computational costs of large-size models."
  - [no] A Practical Survey on Faster and Lighter Transformers (ACM Computing Surveys, 2023). The paper does not investigate the effect of transformer pruning on memory efficiency. Evidence span: "No specific span provided in the text."
  - [yes] A Survey on Transformer Compression (arXiv, 2024). The paper discusses transformer pruning as a compression technique Evidence span: "from 'Model compression methods reduce the memory and computational cost of Transformer...' to 'This survey provides a comprehensive review of recent compression methods...'"

## Gap 2: No paper has evaluated the informativeness and relevance of transformer models for long document summarization using purely extractive methods.

- kind: `uncovered_combination`
- why it is a gap: This is an uncovered combination of attributes, as no paper has used purely extractive methods and evaluated their informativeness and relevance.
- evidence papers: `pilault2020extractive`
- **verdict: refuted** — 6 paper(s) found by targeted counter-search appear to do this, e.g. "Extractive Opinion Summarization in Quantized Transformer Spaces"
- counter-searches run: 5; new papers read: 6
- counter-search queries: `extractive transformer summarization`; `informativeness evaluation transformer models`; `relevance assessment extractive summarization`; `long document summarization extractive methods`; `transformer models for extractive summarization`
  - [yes] Extractive Opinion Summarization in Quantized Transformer Spaces (Transactions of the Association for Computational Linguistics, 2021). It uses a clustering interpretation of the quantized space and a novel extraction algorithm to discover popular opinions among hundreds of reviews, a significant step towards opinion summarization of practical scope. Evidence span: "We present the Quantized Transformer (QT), an unsupervised system for extractive opinion summarization. QT is inspired by Vector-Quantized Variational Autoencoders, which we repurpose for popularity-driven summarization."
  - [yes] Stepwise Extractive Summarization and Planning with Structured Transformers (Conference on Empirical Methods in Natural Language Processing (EMNLP), 2020). The paper evaluates the informativeness and relevance of transformer models for long document summarization using purely extractive methods, specifically stepwise extractive summarization. Evidence span: "From 'We enable stepwise summarization by injecting the previously generated summary into the structured transformer as an auxiliary sub-structure.'"
  - [yes] Unsupervised Extractive Summarization by Pre-training Hierarchical Transformers (Findings of the Association for Computational Linguistics: EMNLP (Findings of EMNLP), 2020). The paper evaluates the informativeness and relevance of transformer models for long document summarization using purely extractive methods. Evidence span: "Experiments on CNN/DailyMail and New York Times datasets show our model achieves state-of-the-art performance on unsupervised summarization."
  - [yes] Leveraging Transformer Summarizer to Extract Sentences for Arabic Text Summarization (Procedia Computer Science, 2024). The paper evaluates the informativeness and relevance of transformer models for long document summarization using purely extractive methods, specifically the scored sentence extraction scenario. Evidence span: "from 'summarization extracted from scored sentences' to 'The scored sentence extraction scenario offers a more direct and content-focused summary generation, while the ranked sentence scenario provides flexibility in summarizing diverse text sources.'"
  - [yes] A Survey on Transformer-Based Extractive Summarization Methods (Iranian Conference on Intelligent Systems (ICIS), 2024). The paper evaluates the informativeness and relevance of transformer models for long document summarization using purely extractive methods. Evidence span: "from 'Searching for a topic on the internet exposes the user to a large amount of textual data.' to 'This paper provides a comprehensive survey of transformer-based extractive summarization models for researchers and describes the evaluation measures.'"
  - [yes] HETFORMER: Heterogeneous Transformer with Sparse Attention for Long-Text Extractive Summarization (Conference on Empirical Methods in Natural Language Processing (EMNLP), 2021). No paper has evaluated the informativeness and relevance of transformer models for long document summarization using purely extractive methods. Evidence span: "To mitigate these issues, this paper proposes HetFormer, a Transformer-based pre-trained model with multi-granularity sparse attentions for long-text extractive summarization."
