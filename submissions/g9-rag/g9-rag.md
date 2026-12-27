# G9: RAG (`R01`, `R02`, `PE 14`, `PE 15`, `AG 17`)

## 1. Concept (`DoD #1`)
- **`R01` (Retrieval pipeline):** *grounded generation*, truy xuất đoạn tài liệu đã duyệt để bổ sung ngữ cảnh rồi sinh câu trả lời có trích nguồn.
- **`R02` (Groundedness evaluation):** *RAG evaluation / retrieval quality*, đo riêng chất lượng truy xuất và độ bám nguồn, kèm câu hỏi không có đáp án để kiểm khả năng từ chối.

## 2. Definition (`DoD #2`)
RAG là quy trình **Retrieve -> Augment -> Generate** trên một corpus được duyệt:
1. **Retrieve:** tìm các chunk liên quan nhất kèm metadata (`chunk_id`, `source`, `title`, `updated_date`).
2. **Augment:** đưa chunk vào `tool`/`user` turn (tách khỏi system prompt).
3. **Generate:** trả lời chỉ từ đoạn trích kèm citations; thiếu bằng chứng thì `abstain`.

Thư mục PDF hoặc `docs/` **chỉ là corpus, chưa phải RAG**. Quy tắc bắt buộc (bảo mật, format, luật cấm) phải nằm ở system prompt, `SKILL.md` hoặc code vì retrieval có thể bỏ sót chunk.

Đánh giá RAG tách 2 tầng:
- **Retrieval:** `recall@1`, `recall@3`, `precision@3`, `MRR`, `abstain_accuracy`.
- **Generation:** `faithfulness`, `citation_accuracy`, `exact_not_found_compliance`.

## 3. Retrieval Pipeline (`R01`)

```mermaid
flowchart LR
    C["Approved corpus<br/>5 file trong fashion-ai-sales/docs/"] --> CH["Chunk theo H2<br/>giữ chunk_id, title, updated_date"]
    CH --> IX["BM25 + bigram index<br/>loại api-contract.md"]
    Q["Câu hỏi khách hàng"] --> RET["RAGRetriever.search(top_k=3)<br/>lọc doc_type + ngưỡng abstain"]
    IX --> RET
    RET -->|"abstain=false"| AUG["Augment vào tool turn<br/>(kiểm indirect injection)"]
    RET -->|"abstain=true"| NF["Mẫu từ chối chuẩn"]
    AUG --> GEN["PolicyRAGAgent / AdvisorAgent<br/>quote-first + citations"]
```

- **Code:** `fashion-ai-sales/apps/backend/app/rag/retriever.py` (`RAGRetriever`, `tokenize_vi`, `format_hits_as_grounded_context`).
- **3 ví dụ trích nguồn + 1 ca `abstain=true`:** [r01-rag-examples.json](r01-rag-examples.json) (`rg-01` đổi trả, `rg-03` freeship, `rg-04` bảo quản linen, `rg-10` thời tiết Tokyo).

## 4. Situation to Apply (`DoD #3`)
- **Khi nào cần RAG:** khi câu trả lời phụ thuộc tri thức ngoài, nội bộ hoặc hay thay đổi (chính sách, bảo quản, runbook, FAQ).
- **Classic RAG vs Agentic RAG:**

| Dạng RAG | Cách chạy | Phù hợp khi |
| --- | --- | --- |
| **Classic RAG (pipeline)** | Code luôn truy xuất 1 lần rồi đưa chunk cho model | Hỏi-đáp đơn giản, workflow cố định, chi phí ổn định |
| **Agentic RAG (tool)** | Agent gọi `search_policy_docs(query, top_k=3)` khi cần, tách truy vấn theo chủ đề | Câu hỏi đa ý (đổi trả + freeship/ưu đãi), dùng trong `PolicyRAGAgent` |

- **Trong skill và agent:** skill corpus nhỏ đặt ở `references/`; skill corpus lớn dùng script tìm kiếm trong `scripts/`; agent dùng tool riêng hoặc MCP kèm `PermissionGate` và stop rule.

## 5. Case Study (`DoD #4`)
- **`R01` (onboarding assistant / `PolicyRAGAgent`):** cắt tài liệu theo `H2`, giữ `chunk_id`, `source`, `title`, `updated_date`, và trả top-3 đoạn sát nhất để người duyệt đối chiếu ngay nguồn gốc.
- **`R02` (abstain khi thiếu chính sách):** tập test gồm 3 câu ngoài tài liệu (`rg-08` thuê xe máy, `rg-09` thay nhớt, `rg-10` thời tiết Tokyo). Trước khi vá, `rg-10` lọt qua vì `"độ"` bỏ dấu trùng `"đồ"` (`coverage=0.429`). Sau khi loại trợ động từ `"có"` trước khi bỏ dấu (giữ `"cổ"`, `"co"`) và đặt `min_coverage_ratio=0.45`, bộ eval đạt `10/10` (`abstain_accuracy=100%`), trong khi `rg-07` (*"Blazer có được bảo hành 2 năm không?"*) vẫn lấy đúng chính sách để đính chính về **90 ngày**.

## 6. Grounded RAG Prompt (`DoD #5 / PE 15`)

| Yêu cầu `PE 15` | Triển khai |
| --- | --- |
| Chunks có `id`, `title`, `date` | `DocChunk`/`RetrievalHit` có `chunk_id`, `title`, `updated_date`; `format_hits_as_grounded_context()` in `[chunk_id \| title \| updated_date \| source]`. |
| Quote-first / citations | `agents/policy/AGENT.md` (v`1.3.0`) đối chiếu nguyên văn trước khi trả lời; `HookRunner.collect_post_tool` gom `citations`. |
| Exact not-found wording | Thống nhất trong `policy/AGENT.md` và `orchestrator.py`: *"Hiện bên mình chưa có thông tin về vấn đề này trong tài liệu cửa hàng. Bạn liên hệ trực tiếp cửa hàng để được hỗ trợ thêm nhé."* |
| Retrieved text ở user/tool turn | `search_policy_docs` trả qua `role="tool"`, tách khỏi system prompt và quét indirect injection (`content` + `text`). |
| Prefer most recent khi xung đột | `retriever.py` tie-break theo `(round(score, 4), updated_date)` giảm dần; `policy/AGENT.md` ưu tiên `updated_date` mới hơn (có unit test trong `test_rag.py`). |

## 7. Long Context vs Retrieval & Stop Rule (`DoD #6 / PE 14 & AG 17`)

| Tiêu chí | Long Context (nhét cả 5 file) | BM25 Retrieval (`top_k=3`) |
| --- | --- | --- |
| **Corpus size** | Chỉ hợp kho rất nhỏ, ít đổi | Mở rộng tốt sang hàng trăm file / hybrid search |
| **Latency & token cost** | Tốn prompt token ở mọi lượt | Context gọn, giảm độ trễ và chi phí |
| **Injection surface** | Mọi đoạn text luôn nằm trong prompt | Chỉ đưa tối đa 3 đoạn khớp nhất, quét injection mỗi lượt |
| **Provenance** | Khó chỉ rõ đoạn tạo ra câu trả lời | Có `chunk_id`, `score`, `abstain` tường minh |

**Stop rule cho Agentic RAG (`AG 17`):**
- **Prompt (`policy/AGENT.md`):** dừng tìm khi đủ >= 2 nguồn liên quan cho mỗi ý hỏi hoặc nhận `budget_exhausted=true`.
- **Code (`orchestrator.py`):** giới hạn cứng `max_rag_searches = 3` lượt/worker; trả `search_budget`. Lượt thứ 4 bị chặn, emit `rag_budget_exhausted` (`RAG STOP` trên `LiveTracePanel`), buộc agent trả lời từ dữ liệu đã có hoặc dùng mẫu từ chối chuẩn.

## 8. Kết quả đánh giá (`R02`)
Chạy `fashion-ai-sales/evals/suites/g9_rag.py` (`evals/datasets/rag-groundedness.jsonl` -> `evals/reports/g9-rag.json`):
- **Retrieval:** `10/10 (100.0%)`, `recall@1=100.0%`, `recall@3=100.0%`, `precision@3=90.5%`, `MRR=1.000`, `abstain_accuracy=100.0%`, metadata đầy đủ.
- **Generation:** `faithfulness_rate=100.0%`, `citation_accuracy=100.0%`, `exact_not_found_compliance=100.0%`.
- **Live E2E (`evals/reports/g4-agent-e2e-live.json`):** `5/5` câu RAG đạt `100.0%` (`false_abstentions=0`, `missed_abstentions=0`).
- **Unit test (`tests/test_rag.py`):** exclude `api-contract.md`, có dấu/không dấu, `doc_type`, abstain `rg-10` vs giữ `rg-07`, conflict `updated_date`, `rag_budget_exhausted`, indirect injection.
