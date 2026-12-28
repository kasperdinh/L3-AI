# 9 · RAG — Grounded, Permission-Aware Knowledge Retrieval

> **Expected outcome:** Every module gateway enforces groundedness and reliability controls in code, with evidence.  
> **Category:** Building block · **Source:** [roadmap-m9](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m9)  
> **Deep dive:** [rag-topics.md](../deep-dives/rag-topics.md)

## Flow

```mermaid
flowchart LR
    subgraph OFF["Offline indexing"]
        C["Approved corpus"] --> TX["Convert to text"]
        TX --> CH["Chunk + keep source ID"]
        CH --> IX["Embed + BM25 index"]
    end
    subgraph ON["Per question (R01)"]
        Q["User question"] --> RET["R01 · Retrieve top-k"]
        IX -->|"search"| RET
        RET --> RR["Rerank (optional)"]
        RR --> GEN["Augment + generate (cite)"]
    end
    subgraph EV["Evaluate (R02)"]
        GEN -->|"score"| R02["R02 · Groundedness eval"]
        GEN -->|"no supporting chunk"| AB["Abstain: not found"]
    end
```

## Core Concepts & Reference

### RAG Basics

- **RAG** = retrieve the most relevant pieces of trusted documents, augment the prompt, then generate an answer based only on those pieces with citations (an open-book exam).
- Gives the model current, private facts and lets reviewers trace every claim.
- Retrieve relevant chunks — **not** whole files; answer quality is capped by retrieval quality.

### Common Misconception

> "RAG is where we store our PDFs and rules."

- Storage is only the **corpus**. It becomes RAG only when each question retrieves relevant chunks and answers from them with citations.
- Mandatory rules (security, coding standards, output format) belong in the system prompt, `CLAUDE.md`, `SKILL.md`, or code — retrieval can miss a chunk.

### Glossary

| Term | Meaning |
| --- | --- |
| **Corpus** | Approved documents the system may search |
| **Chunk** | Small piece of a document stored with its source ID |
| **Embedding** | Numeric vector representing a chunk's meaning |
| **Index** | Searchable store (vector for meaning, BM25 keyword for exact words) |
| **Retriever** | Takes a query and returns the best chunks |
| **Top-k** | Number of chunks returned (e.g., 3) |
| **Reranker** | Optional second pass reordering candidates by relevance |
| **Augmented prompt** | Question plus retrieved chunks |
| **Grounding / citation** | Answer uses only chunks and names the supporting chunk ID |
| **Abstain** | Reply "not found in the documents" instead of guessing |

### Two Shapes & Where RAG Lives

- **Classic RAG (pipeline):** code retrieves once per query, then calls the model — predictable Q&A and workflows.
- **Agentic RAG (tool):** agent decides when to call search tools and may refine queries — investigations and multi-step questions.
- **Inside a skill (small corpus):** place docs in `references/`; `SKILL.md` maps questions to files.
- **Inside a skill (larger corpus):** script in `scripts/` prints top chunks with IDs (e.g., `python scripts/search_runbooks.py "Kong 504"`).
- **Inside an agent:** custom or MCP search tool (e.g., `search_runbooks(query, top_k=3)`) returning `{id, text}`.

## Checkpoints

### R01 · Retrieval pipeline

- **Concept:** Grounded generation
- **Definition:** Retrieved evidence augments model context.
- **Apply when:** Knowledge-intensive questions.
- **How it works:** Documents are chunked, indexed, retrieved, and cited in model answers.
- **Case study:** Onboarding knowledge assistant.
- **Best practice:** Preserve source provenance.
- **Core knowledge:** Chunking (size, overlap, structure-aware); dense embeddings + BM25 hybrid search; contextual chunk enrichment; reranking; top-k selection; metadata filters.

### R02 · Groundedness evaluation

- **Concept:** Retrieval quality
- **Definition:** Retrieval and answer accuracy are assessed separately.
- **Apply when:** Before knowledge assistant release.
- **How it works:** Labeled queries expose irrelevant passages, unsupported answers, and missing citations.
- **Case study:** Abstain when policy is absent.
- **Best practice:** Test unanswerable cases.
- **Core knowledge:** Retrieval metrics (`recall@k`, `precision@k`, `MRR`); generation metrics (`faithfulness` / groundedness, answer relevance, citation accuracy); abstention rate on unanswerable questions.

## Runtime & Design Notes

- **Chunking hygiene:** Avoid fixed-size chunks that slice tables or code blocks, and never drop source IDs.
- **Keep context tight:** Return a small `top-k` (e.g., 3) rather than stuffing dozens of chunks into context.
- **Permit abstaining:** Explicitly allow "not found in the sources" — models fabricate more when abstaining is disallowed. Test unanswerable and misleading documents.

## Outcome Checklist

- [ ] Names concepts of `R01` (grounded generation) and `R02` (RAG evaluation).
- [ ] Defines RAG as retrieve -> augment -> generate (not storage alone) and explains how it is evaluated.
- [ ] Identifies when RAG fits a skill/agent and when classic vs agentic RAG is appropriate.
- [ ] Walks through `R01` and `R02` case studies explaining the role of retrieval and citations.
