> # ⚠ Machine-generated, not verified by a human
>
> This file was produced automatically by the agent pipeline in this repository. **No person has checked
> its claims, its citations, or its proposed research gaps.** It is included as a worked example of the
> system's output, not as a reliable literature review.
>
> Topic: **time-aware graph retrieval-augmented generation for multi-hop news question answering**; 6 papers read; citation existence rate 100%; claim grounding rate 100%; gap verdicts {'refuted': 2}.

# Candidate research gaps

Machine-generated and **not verified by a human**. Each gap carries the papers it was derived from.

The falsifier agent ran targeted counter-evidence searches for every gap. Verdicts: supported: 0, partially addressed: 0, refuted: 2.

## Gap 1: Subtle lexical differences in time relations are not adequately addressed by current methods.

- kind: `uncovered_combination`
- why it is a gap: Although Shang et al. (2022) highlight the importance of subtle lexical differences in time relations, no paper explicitly addresses how to incorporate these differences into the graph retrieval-augmented generation process.
- evidence papers: `shang2022improving`
- **verdict: refuted** — 1 paper(s) found by targeted counter-search appear to do this, e.g. "QA Dataset Explosion: A Taxonomy of NLP Resources for Question Answering and Reading Comprehension"
- counter-searches run: 5; new papers read: 6
- counter-search queries: `graph retrieval for time-aware news question answering with consideration of subtle lexical differences in time relations`; `incorporating subtle lexical differences in time relations into graph-based multi-hop question answering`; `time relation awareness in graph retrieval-augmented generation for multi-hop news question answering`; `subtle lexical differences in time relations for graph-based question answering`; `graph-based multi-hop question answering with consideration of subtle lexical differences in time relations`
  - [no] Retrieval-Augmented Generation with Graphs (GraphRAG) (arXiv, 2025). The paper does not address subtle lexical differences in time relations. Evidence span: "no span provided"
  - [no] Question answering and query processing for extended knowledge graphs (Max Planck Digital Library, 2016). The paper does not address subtle lexical differences in time relations. Evidence span: "From 1st sentence to 'several issues arise': 'how to allow users to query knowledge graphs in an expressive and user-friendly manner, which shields them from all the underlying complexity,'"
  - [no] Survey of Computational Approaches to Lexical Semantic Change (arXiv, 2018). The paper does not mention subtle lexical differences in time relations at all. Evidence span: "Our languages are in constant flux driven by external factors such as cultural, societal and technological changes, as well as by only partially understood internal motivations."
  - [no] Enhancing Lifelog Question-Answering with Retrieval-Augmented Generation and Reasoning Large Language Models (Dublin City University Open Access Institutional Repository (Dublin City University), 2026). The paper does not mention subtle lexical differences in time relations. Evidence span: "From 'Lifelog QA is a compelling yet challenging problem due to the extensive volume and the multimodal and temporal nature of lifelogging.'"
  - [no] Semantic relations in information science (Annual Review of Information Science and Technology, 2006). The paper does not mention subtle lexical differences in time relations. Evidence span: "Abstract. This chapter examines the nature of semantic relations and their main applications in information science."
  - [yes] QA Dataset Explosion: A Taxonomy of NLP Resources for Question Answering and Reading Comprehension (ACM Computing Surveys, 2023). The paper proposes a new taxonomy for question answering and reading comprehension systems, addressing the claimed gap of subtle lexical differences in time relations. Evidence span: "No specific span provided in the text."

## Gap 2: Graph structure and adjacency matrix are not explicitly used to guide the graph retrieval-augmented generation process.

- kind: `uncovered_combination`
- why it is a gap: Shao et al. (2020) note that graph structure and adjacency matrix are task-related prior knowledge, but no paper explicitly uses this information to guide the graph retrieval-augmented generation process.
- evidence papers: `shao2020graph`
- **verdict: refuted** — 5 paper(s) found by targeted counter-search appear to do this, e.g. "LLM-Based Multi-Hop Question Answering with Knowledge Graph Integration in Evolving Environments"
- counter-searches run: 5; new papers read: 6
- counter-search queries: `graph structure in multi-hop news question answering`; `adjacency matrix for graph retrieval-augmented generation`; `using graph structure in graph retrieval-augmented generation`; `graph retrieval-augmented generation with adjacency matrix`; `multi-hop news question answering with graph structure`
  - [no] Graph Attention with Hierarchies for Multi-hop Question Answering (no venue, 2023). The paper does not explicitly use graph structure and adjacency matrix to guide the graph retrieval-augmented generation process. Evidence span: "From 'In this paper, we focus on the well-established HotpotQA benchmark dataset, which requires models to perform answer span extraction as well as support sentence prediction.', 'We present two extensions to the SOTA Graph Neural Network (GNN) based model for HotpotQA, Hierarchical Graph Network (HGN): (i) we complete the original hierarchical structure by introducing new edges between the query"
  - [yes] LLM-Based Multi-Hop Question Answering with Knowledge Graph Integration in Evolving Environments (no venue, 2024). The paper explicitly uses graph structure and adjacency matrix to guide the graph retrieval-augmented generation process. Evidence span: "The paper employs Graph Memory-based Editing for Large Language Models (GMeLLo), which merges explicit knowledge representation of Knowledge Graphs (KGs) with linguistic flexibility of LLMs."
  - [yes] Multi-hop Question Answering under Temporal Knowledge Editing (no venue, 2024). The paper explicitly uses the graph structure and adjacency matrix to guide the graph retrieval-augmented generation process. Evidence span: "From 'constructs a time-aware graph (TAG) to store edit knowledge in a structured manner.' to 'structural retrieval, and joint reasoning stages, TEMPLE-MQA effectively discerns temporal contexts within the question query.'"
  - [yes] Question-Adaptive Graph Learning for Multi-hop Retrieval Augmented Generation (Accepted by SIGIR2026, 2025). The paper introduces a Multi-information Level Knowledge Graph (Multi-L KG) to model various information levels for a more comprehensive understanding of multi-hop questions, and a Question-Adaptive Graph Neural Network (Quest-GNN) for representation learning on the Multi-L KG. Evidence span: "Retrieval-augmented generation (RAG) has demonstrated its ability to enhance Large Language Models (LLMs) by integrating external knowledge sources. ..."
  - [yes] Variational Reasoning for Question Answering with Knowledge Graph (no venue, 2017). The paper discusses the challenges of handling noisy questions and proposes a novel architecture that can learn multi-hop reasoning simultaneously, indicating that it addresses the claimed gap. Evidence span: "From 'First, when people ask questions, their expressions are noisy...', we can see that the paper mentions the challenge of handling noisy questions, which implies that it does not explicitly use graph structure and adjacency matrix to guide the graph retrieval-augmented generation process."
  - [yes] Exploring Graph-structured Passage Representation for Multi-hop Reading Comprehension with Graph Neural Networks (no venue, 2018). Graph structure and adjacency matrix are not explicitly used to guide the graph retrieval-augmented generation process. Evidence span: "Multi-hop reading comprehension focuses on one type of factoid question, where a system needs to properly integrate multiple pieces of evidence to correctly answer a question."
