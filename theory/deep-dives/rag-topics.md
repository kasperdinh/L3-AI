# RAG — Deep-Dive Topics (`RAG-01`–`RAG-18`)

> Engineering reference for designing, scaling, and securing retrieval-augmented systems. Start with [Module 9 · RAG](../modules/m9-rag.md) for core concepts, glossary, and evaluation checkpoints (`R01`, `R02`).

## 1. Foundations

| Topic | Summary |
| --- | --- |
| **RAG-01 · One page** | LLM + retriever answers from current, private data instead of frozen weights, reducing stale and hallucinated outputs. |
| **RAG-02 · Reference architecture** | Two separate pipelines: **offline indexing** (`Sources -> Parse + clean -> Chunk + metadata -> Embed batch -> Index vectors + BM25 -> Store`) and **online query**. |

## 2. Ingestion & Indexing

| Topic | Summary |
| --- | --- |
| **RAG-03 · Ingestion & parsing** | `Sources (PDF/HTML/DOCX/tickets) -> Extract (tables, OCR) -> Clean boilerplate -> Dedupe (hash, near-dup) -> Document (text + structure + metadata)`. *Retrieval quality is capped by parsing quality.* |
| **RAG-04 · Chunking strategies** | Match strategy to document structure: **Fixed size** (`N` tokens + overlap), **Recursive** (paragraph -> line -> sentence), **Structure-aware** (heading path), **Semantic** (split on similarity drop). |
| **RAG-05 · Size, overlap, metadata** | Start ~`400` tokens with `10%` overlap; sweep `200`/`400`/`800` on a ~50-question eval set and pick by `recall@5` (never by intuition). Store metadata for filtering, citations, and index rebuilds. |
| **RAG-06 · Embeddings** | Batch (e.g., `128`/call) with retry/backoff -> embed with a single pinned model + version -> normalize unit length -> store `model_name` + dimension. |
| **RAG-07 · Vector indexes (ANN)** | `<100k` vectors or ground truth -> **Flat** (exact brute force); up to `~100M` -> **HNSW** (default, ~1.5–2× memory); very large / GPU -> **FAISS**; billions + tight RAM -> compression (quantization / PQ). |
| **RAG-08 · Vector databases** | Already on Postgres -> **pgvector** (`<~10M` vectors); zero-ops -> managed (e.g., Pinecone serverless); heavy filtering / scale -> Qdrant / Milvus. *DB choice matters less than clean filters.* |

## 3. Retrieval

| Topic | Summary |
| --- | --- |
| **RAG-09 · Retrieval fundamentals** | Order: (1) metadata filters first (tenant, ACL, lang, recency — security), (2) similarity search (`k=20–50`), (3) score threshold calibrated on evals, (4) MMR diversification (`λ=0.5–0.7`), (5) pass top `3–8` chunks to LLM. |
| **RAG-10 · Hybrid search** | Combine **dense** (meaning, synonyms) + **BM25/sparse** (exact terms, codes, IDs) -> fuse rank positions with **RRF** -> top `20` candidates -> rerank. |
| **RAG-11 · Re-ranking** | Retrieve wide (top `50` hybrid, cheap) -> cross-encoder scores `[query] + [doc]` jointly -> keep top `3–8` for LLM. Abstain if top score falls below threshold. |
| **RAG-12 · Query transformation** | Condense chat history into a standalone query; generate `3–5` multi-query paraphrases or **HyDE** (embed a hypothetical answer); retrieve each and fuse via RRF. |
| **RAG-13 · Filtering, routing & access** | Always **pre-filter** tenant/ACL/language *before* ANN search so the index only searches allowed docs. Post-filtering (ANN then drop) risks empty results and **data leaks**. |

## 4. Generation & Advanced Patterns

| Topic | Summary |
| --- | --- |
| **RAG-14 · Context assembly & prompting** | Stable system rules first -> dedupe & merge adjacent chunks -> label chunks (`id`, `title`, `source`, `date`) -> enforce token budget (drop lowest-ranked) -> place best chunks at start/end (mitigate lost-in-middle) -> question last. |
| **RAG-15 · Grounded generation & citations** | Generate with citations -> verify every claim is supported -> repair, re-retrieve, or abstain ("not found") -> return answer with traceable citations. |
| **RAG-16 · Small-to-big & contextual retrieval** | **Parent-child:** index small children (`~200` tok) for exact match, return parent (`~1,500` tok) for context. **Contextual retrieval:** prepend an LLM-generated context header (e.g., `"ACME Q2-2025 10-Q, EMEA"`) before indexing to boost both embedding and BM25 recall. |
| **RAG-17 · GraphRAG** | Extract entities/relations/claims -> resolve entities -> cluster communities (Leiden) -> summarize communities. **Local search** (entities -> neighbours) handles relational queries; **global search** (map-reduce over summaries) handles corpus-wide themes. |
| **RAG-18 · Agentic RAG** | Agent loop (plan/decide/reflect) over search tools (vector, web/API, SQL, graph) -> check "enough evidence?" (else refine query, max `N` steps) -> answer with citations or abstain. |
