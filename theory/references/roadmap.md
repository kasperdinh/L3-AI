# Roadmap Notes — L3-AI Agentic Systems

> Nguồn: https://roadmap-knowledge-flow.vercel.app — "L2c → L3a Technical Skills Roadmap v1.1"
> Tổng hợp 4 bộ: **RM** (roadmap chính, 9 modules + standards), **AI** (18 agent topics), **RAG** (18 topics), **PE** (18 prompt-engineering topics).
> Nguồn data: `text/*.md` (đã scrape từ SVG diagram của Archify).

---

## 0. Bức tranh tổng thể (RM overview)

Lộ trình L2c → L3a gồm 9 module, xếp từ building blocks → agentic systems → production runtime:

| #   | Module                 | Phạm vi      | Vai trò                                 |
| --- | ---------------------- | ------------ | --------------------------------------- |
| 1   | **Prompting**          | P01–P03      | Instructions → injection robustness     |
| 2   | **Skill**              | S01, S03–S07 | SKILL.md lifecycle, reusable procedures |
| 3   | **Tool Calling / MCP** | T01–T03      | Schema → permissions → execution        |
| 9   | **RAG**                | R01–R02      | Retrieve, cite, abstain                 |
| 4   | **Agent**              | A01–A08      | Bounded autonomy, agent loop            |
| 5   | **Multi-agent**        | M01–M03      | Parallel, isolated sessions             |
| 6   | **Orchestrator**       | O01–O03      | Delegate → workers → synthesise         |
| 7   | **Workflow**           | W01–W03      | Chains → shipped product                |
| 8   | **Harness**            | H01–H02      | The runtime around the model            |

**Cross-cutting standards (X):**

- **X1 Gateway standard** — error classification, retry policy, safety gates.
- **X2 Pattern chooser** — decision tree chọn pattern đơn giản nhất đủ dùng.
- **X3 Architecture** — cách 9 layer kết nối (building blocks / runtime patterns / infra).

**Nguyên tắc xuyên suốt:**

- _"Start simple, escalate on evidence"_ — không nhảy thẳng vào multi-agent/orchestrator.
- Mọi module đều đi qua **Evaluation gateway** (gate: pass → next module).
- **Fail visibly** — không tự-sửa open-ended, không silent truncation.

---

## 1. RM — Roadmap chính (9 modules + 3 standards)

### M1 · Prompting (P01–P03)

- **P01** Instruction + context — task, context, constraints, format.
- **P02** Few-shot examples — 3–5 `<example>` cases đa dạng.
- **P03** Prompt robustness — injection matrix, rules enforce bằng code.
- Gate: validate output (schema check) → Evaluation gateway (≥90% schema-valid, holdout gain) → next.

### M2 · Skill (S01, S03–S07)

- **S01** Skill anatomy — `SKILL.md` với name + description.
- **S04** Triggers — description quyết định routing.
- **S05** Runtime — scripts chạy qua host tools.
- **S06** Instructions — workflow, checklist, loop cap.
- **Three-tier loading**: metadata → SKILL.md → files (lazy).
- **S03** Testing + safety — so với baseline, negative cases.
- **S07** Distribution — owner, version, review, retire.
- Gate: precision/recall của trigger, phải beats baseline.

### M3 · Tool Calling / MCP (T01–T03)

- Model propose tool (name + typed args) → host validate schema → permission check (allow/ask/deny) → MCP server execute (JSON-RPC stdio/HTTP) → tool_result / is_error.
- **T01** Validate against schema. **T02** MCP execution. **T03** Authorization.
- Denied → `is_error`, log, không retry mù.
- Gate: selection accuracy, denied-call test.

### M9 · RAG (R01–R02) — xem section RAG bên dưới

- R01 Retrieve top-k (metadata filters, chunk IDs) → rerank optional → augment + generate, cite mỗi claim.
- R02 Groundedness eval: recall@k, faithfulness, citations. **Abstain** khi không đủ bằng chứng.

### M4 · Agent (A01–A08)

- **A01** Bounded loop: task + tools + limits → call model → read `stop_reason` (tool_use / end_turn / other) → validate → approve → run → append `tool_result` → loop.
- Limits: turns, tokens, deadline → escalate/partial.
- **A02** Planning + state (persist plan ngoài context). **A04** Runtime + tool belt.
- Completion gate: tests, schema, rubric → Done (verified).

### M5 · Multi-agent (M01–M03)

- Chỉ parallelise phần separable. **M02** Delegation brief: objective, scope, tools, output, budget.
- Mỗi worker = session riêng trong worktree (own context, own files).
- **M03** Reconcile: detect conflicts, name owner → shared tests pass → eval gateway (beats single-agent baseline).

### M6 · Orchestrator (O01–O03)

- Cho request variable/complex, subtasks chưa biết trước.
- **O01** Plan, route, delegate (lead plans, workers execute).
- **O02** Retries + budgets — một retry owner per call path.
- **O03** Evaluator — rubric, independent, bounded.
- Failure → best partial + status, never silent truncation.

### M7 · Workflow (W01–W03)

- **W01** Stage + gate check — validate trước khi pass on. Router + confidence threshold → escalate/safe default.
- **W02** Fan-out (sectioning/voting) → fan-in + evaluator (merge, rank, vote, judge).
- **W03** Shipped GenAI solution — kill switch, rollback, monitoring.

### M8 · Harness (H01–H02)

- **H01** Harness run loop: context manager builds request → model proposes → permissions + hooks → tool registry executes → tracer logs (one trace ID per run) → limits check.
- **H02** Skill lifecycle: startup scan skill folders → model match by description → harness load SKILL.md → reads files/runs scripts.
- Harness components (X3): loop controller, tool executor, context+skill loader, permissions+hooks+limits, state+tracer (replayable runs).

### X1 · Gateway standard — Error classification trước khi retry

| Loại lỗi                                               | Hành động                                                                           |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| 429 / 529 / 5xx / timeout (transient)                  | Backoff + jitter, honour retry-after, max 3 → fallback/escalate                     |
| Schema mismatch / bad JSON (invalid output)            | Re-prompt 1–2 lần với exact validation error → fail visibly                         |
| Not found / conflict (tool business error)             | `is_error` + agent re-plan trong turn limit                                         |
| 400 / 401 / 403 / refusal / non-idempotent side effect | **Never retry** — stop, log, escalate to human; side effect chỉ với idempotency key |

### X2 · Pattern chooser — decision tree

```
One prompt enough? → Prompting (single call)
Tools + path known? → Workflow (chain, route)
Tools + path unknown? → Agent (single loop)
Parallel subtasks? → Multi-agent
Plan + delegate? → Orchestrator
Private/changing data? → RAG as a tool
```

Escalate khi: procedure reusable → +skill; cần gates/parallel → workflow stages; context overflow/independent → multi-agent; workers cần coordination → orchestrator; luôn cap depth, fan-out, budget; agentic RAG khi agent cần refine query.

### X3 · Architecture — 3 tầng

- **Building blocks** (model works with): Prompting, Skill, Tool Calling/MCP, RAG.
- **Runtime patterns** (how work gets done): Agent, Multi-agent, Orchestrator, Workflow.
- **Infrastructure** (harness runs everything): Loop controller, Tool executor, Context+skill loader, Permissions+hooks+limits, State+tracer.

---

## 2. AI — AI Agents (18 topics)

### Nhóm I · Foundations

- **T01 Autonomy dial** — Spectrum: Single call (~1) → Prompt chain (2–5) → Router (2–3) → Agent loop (3–50) → Multi-agent (10–500 calls). Escalate khi: eval shows failure / path unpredictable / cần breadth.
- **T02 Agent loop** — Observe → think → act → stop; các cách dừng loop.
- **T03 Tool calling** — Contract `tool_use ↔ tool_result`.

### Nhóm II · Reasoning & memory

- **T06 Planning** — Plan-and-execute, replan khi cần.
- **T07 Reflection** — Verify loop với capped rounds; verifier strength quan trọng.
- **T08 Memory** — Write path matters; semantic / episodic / procedural memory.
- **T09 Durable execution** — Checkpoint + idempotency, resume an toàn sau crash.

### Nhóm III · Agent patterns

- **T10 Chaining & routing** — Gated chain, typed router; rẻ và testable.
- **T11 Orchestrator-workers** — Bounded fan-out, synthesis từ worker outputs.
- **T12 Evaluator-optimizer** — Score against a bar, keep the best.
- **T14 A2A lifecycle** — Task states; phân biệt **MCP** (tool→agent) vs **A2A** (agent↔agent).

### Nhóm IV · Applied agents

- **T15 Coding agents** — Sandbox loop + human review.
- **T16 Computer use** — Screenshot → act → verify.
- **T17 Research agents** — Lead + sub-agents → cited report.

_(T04 Designing tools, T05 Context engineering, T13 Multi-agent: có trong overview nhưng chưa scrape text — xem `ai/overview.md`.)_

---

## 3. RAG — Retrieval-Augmented Generation (18 topics)

### Foundations

- **RAG-01 One page** — LLM + retriever: trả lời từ data của bạn thay vì chỉ frozen weights → tránh stale/hallucinated.
- **RAG-02 Reference architecture** — 2 pipelines: **offline indexing** (Sources → Parse+clean → Chunk+metadata → Embed batch → Index vectors+BM25 → Store) và **online query**.

### Ingestion & indexing

- **RAG-03 Ingestion & parsing** — Sources (PDF/HTML/DOCX/tickets) → Extract (tables, OCR) → Clean boilerplate → Dedupe (hash, near-dup) → Document (text+structure+metadata). _Retrieval quality bị cap bởi parsing quality._
- **RAG-04 Chunking strategies** — Chọn theo loại document: Fixed size (N tokens + overlap) / Recursive (paragraph→line→sentence) / Structure-aware (heading path) / Semantic (cắt khi similarity drop).
- **RAG-05 Size, overlap, metadata** — Start ~400 tok, 10% overlap; sweep 200/400/800 trên **50-question eval set**, chọn theo recall@5 (không phải "nhìn có vẻ đúng"). Metadata cho filter, citation, rebuild.
- **RAG-06 Embeddings** — Batch 128/call + retry/backoff → embedding model (cùng model+version) → normalize unit length → vectors (lưu model_name + dim).
- **RAG-07 Vector indexes (ANN)** — Decision: <100k vectors hoặc cần ground truth → **Flat** (brute force, exact); ~100M → **HNSW** (default, 1.5–2× memory); rất lớn/GPU → FAISS; hàng tỷ + RAM chật → compression (quantization/PQ).
- **RAG-08 Vector databases** — Đã có Postgres → **pgvector** (<~10M vectors); cần zero ops → managed (Pinecone serverless); heavy filters/scale → Qdrant/Milvus. _DB ít quan trọng hơn filters._

### Retrieval

- **RAG-09 Retrieval fundamentals** — Order: metadata filters first (tenant, ACL, lang, recency — security) → similarity search (k=20–50 candidates) → score threshold (calibrated on evals) → MMR diversify (λ 0.5–0.7) → gửi 3–8 chunks cho LLM.
- **RAG-10 Hybrid search** — Dense (meaning, synonyms) + BM25/sparse (exact terms, codes, names) → **RRF** fuse rank positions → top 20 candidates → rerank.
- **RAG-11 Re-ranking** — Retrieve wide (top 50 hybrid, rẻ) → cross-encoder đọc [query]+[doc] cùng nhau → top 5 (giữ 3–8) → LLM. Abstain nếu best score dưới threshold.
- **RAG-12 Query transformation** — Condense (history+follow-up=standalone) → multi-query (3–5 paraphrases) / HyDE (viết fake answer rồi embed) → retrieve each → fuse bằng RRF.
- **RAG-13 Filtering, routing & access** — **Pre-filter là đúng**: filter tenant/ACL/lang trước ANN → ANN trong allowed set → chỉ trả data user được xem. Post-filter (ANN rồi mới drop) rủi ro: ít/zero kết quả và **có thể leak**.

### Generation

- **RAG-14 Context assembly & prompting** — System rules first (stable) → dedupe+merge adjacent chunks → label chunks (id/title/source) → token budget (drop lowest-ranked) → best chunks ở đầu và cuối context → question last.
- **RAG-15 Grounded generation & citations** — Generate with citations → verify claims (mỗi câu phải được support) → repair/re-retrieve hoặc abstain "I don't know" → return answer + clickable citations.
- **RAG-16 Small-to-big & contextual retrieval** — **Parent-child**: index children ~200 tok, match chính xác rồi trả parent ~1,500 tok. **Contextual retrieval**: thêm LLM-generated context line vào chunk ("ACME Q2-2025 10-Q, EMEA") lúc index → embed+BM25 tốt hơn.
- **RAG-17 GraphRAG** — Extract entities/relations/claims → entity resolution → cluster (Leiden → communities) → community summaries. Query: local search (entities→neighbours) cho câu hỏi quan hệ; global search (map over summaries) cho câu hỏi tổng quát → reduce to one answer.
- **RAG-18 Agentic RAG** — Agent loop (plan/decide/reflect) với tools: vector search, web/live API, SQL, graph → check "enough evidence?" (else refine, max N steps) → answer + cite.

---

## 4. PE — Prompt Engineering (18 topics)

### Foundations

- **PE-01 Prompting in 2026** — 6 quality levers: **Instructions** (task+bar, constraints, tone), **Context** (docs, data, why), **Examples** (3–5 diverse, edge cases) | **Output contract** (schema, length, format, tags), **Reasoning** (thinking, effort, chains, tools), **Evaluation** (test set, graders, versions, A/B).
- **PE-02 Anatomy of a prompt** — 6 phần của production prompt.
- **PE-03 System vs user prompts** — System = standing brief của operator; user = per-request.
- **PE-04 Clear instructions** — Viết như brief cho đồng nghiệp mới: cụ thể, có bar đo lường.
- **PE-05 Zero/few-shot** — Zero-shot chỉ instructions; few-shot thêm worked examples.
- **PE-06 Delimiters & XML tags** — Tags phân tách instructions vs data, chống injection.

### Reasoning & workflows

- **PE-07 Chain-of-thought** — Bắt model reason trước khi answer → accuracy cao hơn trên math/logic.
- **PE-08 Thinking models & effort** — Adaptive thinking; chọn effort level phù hợp cost/quality.
- **PE-09 Decomposition & prompt chaining** — Split task phức tạp thành chuỗi prompt tập trung, mỗi bước có check.
- **PE-10 Self-consistency & ensembles** — Sample nhiều answers độc lập → majority vote.
- **PE-11 ReAct & tool-use prompting** — Interleave reasoning + actions (Thought → Action → Observation).
- **PE-12 Structured output** — Code consume answer → dùng schema/JSON mode, đừng "xin" JSON bằng prompt.

### Production concerns

- **PE-13 Role & persona** — Role trong system prompt set perspective/vocabulary (dùng tiết chế, không phải trick).
- **PE-14 Long-context prompting** — 1M tokens: paste cả repo/docs; vẫn cần chỉ dẫn chỗ quan trọng, lost-in-middle.
- **PE-15 RAG prompts & citations** — Prompt biến retrieved chunks thành câu trả lời có citation.
- **PE-16 Reducing hallucinations** — Grounding, citations, "I don't know", temperature thấp, verify.
- **PE-17 Image & multimodal** — Screenshots, charts, scans, photos; viết prompt chỉ rõ cần extract gì.
- **PE-18 Templates & variables** — Tách fixed prompt khỏi per-request data; version + test templates.

---

## 5. Thứ tự học đề xuất (tổng hợp từ X2 + overview)

1. **PE foundations** (01–06) → **RAG foundations** (01–05) → **RM M1–M3** (Prompting, Skill, Tool/MCP).
2. **RM M4 Agent** → **AI foundations** (T01–T03) → **AI reasoning/memory** (T06–T09).
3. **AI patterns** (T10–T14) → **RM M5–M6** (Multi-agent, Orchestrator).
4. **RM M7–M8** (Workflow, Harness) → **RAG nâng cao** (09–18) → **AI applied** (T15–T17).
5. Xuyên suốt: **X1 gateway standard** (error/retry) và **X2 pattern chooser** áp dụng ở mọi bước; mọi module kết thúc bằng evaluation gate.

---

## 6. Checklist theo dõi tiến độ

- [ ] **Prompting**: viết prompt có đủ 6 phần (instruction/context/examples/output/reasoning/eval); test injection.
- [ ] **Skill**: đóng gói procedure thành SKILL.md, đo trigger precision/recall.
- [ ] **Tool/MCP**: schema-validated tools, permission allow/ask/deny, is_error handling.
- [ ] **RAG**: ingestion sạch → chunking đúng → hybrid+rerank → pre-filter ACL → grounded answer có citation + abstain.
- [ ] **Agent**: bounded loop với limits rõ, stop_reason handling, completion gate.
- [ ] **Multi-agent/Orchestrator**: chỉ khi single-agent fail; có budget + evaluator + reconcile.
- [ ] **Workflow**: stages có gate, router có confidence threshold, ship kèm kill switch/rollback/monitoring.
- [ ] **Harness**: run loop + permissions + tracer (replayable) + skill loader.
- [ ] **Gateway**: phân loại lỗi trước retry; transient→backoff, invalid→re-prompt, permanent→escalate human.
