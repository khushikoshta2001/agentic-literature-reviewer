> Machine-generated literature review. **Not verified by a human.** Citation keys resolve to `references.bib`, which contains only papers returned by the Semantic Scholar, arXiv or OpenAlex APIs.

**Time-Aware Graph Retrieval for Multi-Hop News Question Answering: A Literature Review**

The body of work covered in this literature review focuses on the development of time-aware graph retrieval systems for multi-hop news question answering. This area of research aims to improve the performance of question answering models by incorporating temporal information from news articles and graphs. The papers in this review cover various aspects of time-aware graph retrieval, including challenges, methods, and evaluation metrics.

**Multi-Hop Question Answering**

Papers in this group focus on developing frameworks and methods for answering multi-hop questions over knowledge graphs. The key challenge in this area is to reason over complex temporal relationships between entities in the knowledge graph. Shang et al. [shang2022improving] proposed a time-sensitive question answering (TSQA) framework that incorporates temporal information from the knowledge graph to improve the accuracy of question answering. The framework achieves a 32% error reduction on complex questions and is evaluated on a new benchmark for question answering over temporal knowledge graphs.

Xu et al. [xu2021dynamic] proposed a dynamic semantic graph construction and reasoning framework for explainable multi-hop science question answering. The framework achieves high explainability on OpenBookQA and a new state-of-the-art result on ARC-Challenge. However, the framework has limitations, including low confidence when retrieving evidence facts and a lack of transparent reasoning process.

Dong et al. [dong2023hierarchy] proposed a hierarchy-aware multi-hop question answering framework that incorporates tree-like structures into the knowledge graph. The framework achieves a higher ranking than the state-of-the-art multi-hop baselines but requires non-trivial expertise to identify appropriate hierarchies.

Xu et al. [xu2021exploiting] proposed a chain-guided retriever-reader framework that exploits reasoning chains for multi-hop science question answering. The framework achieves effective results on two challenging multi-hop science QA tasks but has limitations, including the need for corpus-specific annotations and human-annotated entity mentions.

**Multi-Hop Retrieval**

Papers in this group focus on improving the performance of multi-hop retrieval models using graph-based methods. Ghassel et al. [ghassel2025hierarchical] proposed a hierarchical lexical graph for enhanced multi-hop retrieval that incorporates lexical relationships into the knowledge graph. The graph achieves outperforming results on a synthetic dataset but lacks complexity required to rigorously evaluate multi-hop summarization systems.

Yan et al. [yan2026question] proposed a question-adaptive graph learning framework for multi-hop retrieval augmented generation. The framework achieves high-hop question improvement but struggles to fully understand complex semantic structures and is susceptible to irrelevant noise during retrieval.

**Comparison of Approaches**

The papers in this review propose various approaches to incorporating temporal information into multi-hop question answering models. Shang et al. [shang2022improving] and Dong et al. [dong2023hierarchy] propose frameworks that incorporate temporal information from the knowledge graph, while Xu et al. [xu2021dynamic] and Xu et al. [xu2021exploiting] propose frameworks that exploit reasoning chains and dynamic semantic graph construction, respectively. Ghassel et al. [ghassel2025hierarchical] and Yan et al. [yan2026question] propose frameworks that incorporate lexical relationships and question-adaptive graph learning, respectively.

**Challenges and Limitations**

The papers in this review highlight several challenges and limitations in incorporating temporal information into multi-hop question answering models. These include the need for expertise to identify appropriate hierarchies, the lack of transparent reasoning processes, and the susceptibility to irrelevant noise during retrieval. Additionally, the papers highlight the need for more complex benchmarks to rigorously evaluate multi-hop summarization systems.

**What the Papers Do Not Cover**

The papers in this review do not cover the use of knowledge graphs in multi-hop news question answering. While some papers mention the use of knowledge graphs, they do not provide a comprehensive analysis of the strengths and weaknesses of using knowledge graphs in this context.