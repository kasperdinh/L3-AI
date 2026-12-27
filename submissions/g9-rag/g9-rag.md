# G9 · RAG (`R01`, `R02`, `PE 14`, `PE 15`, `AG 17`)

## 1. Concept (`DoD #1`)
- **`R01` — Retrieval pipeline:** *grounded generation* (truy xuất đúng đoạn tài liệu đã duyệt để bổ sung vào ngữ cảnh, rồi sinh câu trả lời bám nguồn và có trích dẫn).
- **`R02` — Groundedness evaluation:** *RAG evaluation / retrieval quality* (đo riêng chất lượng truy xuất và độ bám nguồn của câu trả lời, kèm các ca không có đáp án để kiểm khả năng từ chối).

## 2. Definition (`DoD #2`)
RAG là quy trình **Retrieve → Augment → Generate** trên một nguồn tri thức được duyệt (corpus):
1. **Retrieve:** nhận câu hỏi, tìm các đoạn (`chunk`) liên quan nhất kèm metadata nguồn (`chunk_id`, `source`, `title`, `updated_date`).
2. **Augment:** ghép các đoạn đó vào lượt hội thoại (`tool`/`user` turn, tách biệt system prompt).
3. **Generate:** chỉ trả lời dựa trên đoạn trích kèm trích dẫn; nếu không đủ bằng chứng thì từ chối (`abstain`) thay vì suy đoán.

Một kho PDF hay thư mục `docs/` **chỉ là corpus, chưa phải RAG**. Các quy tắc bắt buộc (bảo mật, chuẩn đầu ra, chính sách cấm) phải đặt trong system prompt, `SKILL.md` hoặc code vì truy xuất có thể bỏ sót chunk.

**Cách đánh giá hệ thống RAG (tách 2 tầng):**
- *Tầng truy xuất (Retrieval):* `recall@1`, `recall@3`, `precision@3`, `MRR`, `abstain_accuracy` (có nhận diện đúng câu ngoài tài liệu không).
- *Tầng trả lời (Generation):* `faithfulness` (số liệu/khẳng định bám chunk), `citation_accuracy` (nguồn trích khớp chunk đã truy xuất), và `exact_not_found_compliance` (trả đúng mẫu từ chối chuẩn).

## 3. Kiến trúc Retrieval Pipeline (`R01`)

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

- **Mã nguồn:** `fashion-ai-sales/apps/backend/app/rag/retriever.py` (`RAGRetriever`, `tokenize_vi`, `format_hits_as_grounded_context`).
- **3 ví dụ trả lời có trích nguồn + 1 ca `abstain=true`:** `submissions/g9-rag/r01-rag-examples.json` (`rg-01` đổi trả, `rg-03` freeship, `rg-04` bảo quản linen, `rg-10` thời tiết Tokyo).

## 4. Situation to Apply (`DoD #3`)
- **Khi nào cần RAG:** khi câu trả lời phụ thuộc tri thức ngoài, riêng tư hoặc hay thay đổi (chính sách cửa hàng, hướng dẫn bảo quản, runbook, FAQ) mà model không thể nhớ chắc từ dữ liệu huấn luyện.
- **Classic RAG vs Agentic RAG:**

| Dạng RAG | Cách chạy | Khi nào phù hợp |
| --- | --- | --- |
| **Classic RAG (pipeline)** | Code luôn truy xuất 1 lần rồi đưa chunk vào model | Hỏi-đáp đơn giản, workflow cố định, chi phí/độ trễ dự đoán được |
| **Agentic RAG (tool)** | Agent chủ động gọi `search_policy_docs(query, top_k=3)` và có thể tách truy vấn theo chủ đề | Câu hỏi nhiều ý (vd: vừa hỏi đổi trả vừa hỏi freeship/ưu đãi) — áp dụng trong `PolicyRAGAgent` |

- **Triển khai trong Skill và Agent:**
  - *Skill, corpus nhỏ:* đặt file trong `references/` và chỉ dẫn đọc trong `SKILL.md` (như `size-advisor`).
  - *Skill, corpus lớn:* script tìm kiếm trong `scripts/` trả `chunk_id + text`.
  - *Agent:* tool tìm kiếm riêng/MCP (`search_policy_docs`) kèm `PermissionGate` và stop rule.

## 5. Case Study Walkthrough (`DoD #4`)
- **`R01` — Onboarding knowledge assistant / `PolicyRAGAgent`:** thay vì nhét toàn bộ tài liệu công ty/cửa hàng vào prompt, retriever cắt tài liệu theo mục, giữ `chunk_id/source/title/updated_date`, và trả top-3 đoạn sát nhất. Nhờ đó người duyệt đối chiếu ngay câu trả lời với đúng mục gốc (tránh bịa điều kiện đổi trả hoặc thời hạn bảo hành).
- **`R02` — Abstain when policy is absent (`rg-08..rg-10`):** bộ đánh giá gồm cả câu hỏi *không có trong tài liệu* (thuê xe máy Đà Lạt, thay nhớt xe máy, thời tiết Tokyo). Trước khi vá, `rg-10` lọt qua vì từ `"độ"` mất dấu trùng `"đồ"` (`coverage=0.429`). Sau khi loại động từ `"có"` trước khi bỏ dấu (giữ nguyên `"cổ"`, `"co"`) và nâng `min_coverage_ratio=0.45`, retrieval tách sạch `10/10` ca (`abstain_accuracy=100%`) trong khi `rg-07` (*"Blazer có được bảo hành 2 năm không?"*) vẫn truy xuất đúng chính sách để đính chính về `30 ngày`.

## 6. Grounded RAG Prompt (`DoD #5 / PE 15`)

| Yêu cầu `PE 15` | Cách triển khai trong `fashion-ai-sales` |
| --- | --- |
| Chunks có `id`, `title`, `date` | `DocChunk` / `RetrievalHit` trong `retriever.py` luôn có `chunk_id`, `title`, `updated_date` (`YYYY-MM-DD`); hàm `format_hits_as_grounded_context()` định dạng `[chunk_id \| title \| updated_date \| source]`. |
| Quote-first / citations | `agents/policy/AGENT.md` (v`1.3.0`) yêu cầu đối chiếu nguyên văn câu/số liệu trước khi trả lời và gắn `citations` qua `HookRunner.collect_post_tool`. |
| Exact not-found wording | Chuẩn hóa 1 câu duy nhất ở cả `policy/AGENT.md` và `orchestrator.py`: *"Hiện bên mình chưa có thông tin về vấn đề này trong tài liệu cửa hàng. Bạn liên hệ trực tiếp cửa hàng để được hỗ trợ thêm nhé."* |
| Retrieved text nằm ở user/tool turn | Kết quả `search_policy_docs` trả về qua `role="tool"` trong vòng lặp hội thoại, tách hẳn khỏi system prompt tĩnh, kèm quét indirect prompt injection (`content` + `text`). |
| Prefer the most recent khi xung đột | `retriever.py` tie-break theo `(round(score, 4), updated_date)` giảm dần; `policy/AGENT.md` quy định ưu tiên nguồn có `updated_date` mới hơn khi hai đoạn mâu thuẫn (đã có unit test kiểm chứng). |

## 7. Long Context vs Retrieval & Stop Rule (`DoD #6 / PE 14 & AG 17`)

### Chọn BM25 Retrieval thay vì Long Context (`PE 14`)

| Tiêu chí | Long Context (nhét cả 5 file) | BM25 Retrieval (`top_k=3`) |
| --- | --- | --- |
| **Corpus size** | Chỉ hợp khi kho tài liệu rất nhỏ và ít đổi | Mở rộng dễ sang hàng trăm file / hybrid search |
| **Latency & token cost** | Tốn prompt token lặp lại ở mọi lượt chat | Giữ context gọn, giảm độ trễ và chi phí gateway |
| **Injection surface** | Mọi đoạn text nhạy cảm luôn nằm trong prompt | Chỉ đưa tối đa 3 đoạn khớp nhất và quét injection từng lượt |
| **Provenance** | Khó chỉ rõ đoạn nào tạo ra câu trả lời | Có sẵn `chunk_id`, `score`, `abstain` tường minh |

### Stop rule cho Agentic RAG (`AG 17`)
- **Trong prompt (`policy/AGENT.md`):** dừng tìm ngay khi đã thu đủ `>= 2` nguồn liên quan cho mỗi ý hỏi hoặc nhận báo `budget_exhausted=true`.
- **Trong code (`orchestrator.py`):** giới hạn cứng `max_rag_searches = 3` lượt `search_policy_docs` mỗi lần chạy worker; trả `search_budget` (`used`, `max`, `remaining`) mỗi lần gọi. Lần gọi thứ 4 bị chặn, trả `budget_exhausted=true`, emit sự kiện `rag_budget_exhausted` (hiển thị `RAG STOP` trên `LiveTracePanel`), và ép agent tổng hợp kết quả hiện có hoặc dùng mẫu từ chối chuẩn.

## 8. Kết quả đánh giá (`R02`)
Chạy tái lập bằng `fashion-ai-sales/apps/backend/.venv/bin/python fashion-ai-sales/evals/suites/g9_rag.py` (dữ liệu tại `evals/datasets/rag-groundedness.jsonl`, kết quả tại `evals/reports/g9-rag.json`):
- **Retrieval:** `10/10 (100.0%)` | `recall@1=100.0%` | `recall@3=100.0%` | `precision@3=90.5%` | `MRR=1.000` | `abstain_accuracy=100.0%` | metadata đủ `chunk_id + title + updated_date`.
- **Generation (tách riêng):** `faithfulness_rate=100.0%` | `citation_accuracy=100.0%` | `exact_not_found_compliance=100.0%`.
- **Kiểm thử code (`tests/test_rag.py`):** exclude `api-contract.md`, truy xuất có dấu/không dấu, filter `doc_type`, abstain `rg-10` vs giữ `rg-07`, conflict resolution theo `updated_date`, stop rule `rag_budget_exhausted`, và phát hiện indirect injection.
