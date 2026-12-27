# G7, G8 & G9 — Workflow, Harness & RAG

## 1. G7 · Workflow & Production Readiness (`W01–W04`)

- **Chaining / Routing (`W01`):** Triển khai tường minh tại `fashion-ai-sales/apps/backend/app/harness/workflow.py` (`input_gate → route_confidence_gate → stage_output_gate → finalize/escalate`). Gate fail-fast dừng ngay khi lỗi fatal và ghi `dead_letter` + log chứng minh tại `submissions/w01-workflow-logs.json`.
- **Parallel & Evaluator (`W02`):** `advisor || policy` chạy song song có `worker_timeout_seconds=45` từng nhánh; fan-in dùng `cross_check_and_merge()` (lọc trùng chính sách, phát hiện & xử lý xung đột ngưỡng freeship, chấm rubric 6 điểm). Benchmark Quality vs Cost lưu tại `fashion-ai-sales/evals/workflow_eval.py` và `fashion-ai-sales/evals/workflow-eval-results.json`.
- **Production readiness (`W03`, `W04`):** Xem runbook đầy đủ tại `submissions/w03-production-readiness.md`.
  - **Owner:** `BaoDN7` (`GET /api/meta`), **Live URL:** `https://l3-ai.dinhnhatbao.com`.
  - **User feedback loop:** nút `Hữu ích` / `Chưa ổn` dưới mỗi câu trả lời → `POST /api/feedback` lưu vào SQLite (`feedback` table, tự redact secret).
  - **Kill switch:** `AGENT_KILL_SWITCH=true` (trả `SERVICE_PAUSED`, giữ nguyên UI catalog & giỏ hàng).
  - **Rollback:** `git revert` + CI/CD (`ci.yml` → `deploy.yml`); ghim model qua `.env`, prompt versioned qua `template_id/version/content_hash`.
  - **Tracing & Cost Reporting:** `GET /api/ops/metrics?days=30` báo cáo `latency_p50_ms`, `latency_p95_ms`, `error_rate`, `by_model` token & `est_cost_usd`, `feedback.positive_rate`, và trạng thái `slo`.

## 2. G8 · Harness (`H01–H02`, `AG 18`)

- **Định nghĩa:** Harness là lớp runtime bao quanh model để quản lý context, tool execution, quyền, hooks, retry, logging, và eval — model chỉ *đề xuất*, harness mới là nơi *thực thi và cưỡng chế luật*.
- **Phân tách Model vs Harness:**
  - *Model đề xuất:* ý định/worker (`OrchestratorPlan`), `tool_use`, nội dung câu trả lời.
  - *Harness thực thi:* `loader.py` (3-tier skill & versioned templates), `hooks.py` (injection + `session_id` + `redact_secrets`), `schema_validator.py`, `permissions.py`, `mcp_client.py`, `orchestrator.py` (timeouts, budgets, `worker_finalize`, trace).
- **Cách skill chạy trong harness (`H02`):**
  1. *Discovery (Tier 1):* `render_skill_catalog()` đưa `name`, `description`, danh sách tài nguyên vào `<available_skills>`.
  2. *Selection & Loading (Tier 2):* model gọi `load_skill` (hoặc user gõ `/skill`) → emit `skill_invoked`.
  3. *Resource read (Tier 3):* gọi `read_skill_resource` (khóa trong `references/` & `assets/`) → emit `skill_resource_read`.
  - Khi skill chạy sai, lần theo 3 mốc log: có trong `<available_skills>` không → có `skill_invoked` không → có `skill_resource_read` không.
- **So sánh tự viết vs framework sẵn (`AG 18`):**

| Tiêu chí | Harness tự viết (hiện tại) | Framework (LangGraph / Claude Agent SDK) |
| --- | --- | --- |
| Persistence / Checkpointing | SQLite `session_states` + `traces` (đơn giản, đủ local) | Graph state checkpoint mạnh hơn, hỗ trợ time-travel |
| Approvals (HITL) | `PermissionGate` + `confirm_token` UI rõ ràng | Có interrupt/resume tích hợp sẵn |
| Tracing | SSE `LiveTracePanel` + SQLite JSON (không tốn infra) | Tích hợp sâu LangSmith / OTel |
| Sandbox / Complexity | Ít dependency, tương thích Python 3.9, dễ hiểu toàn bộ | Thêm abstraction & yêu cầu Python 3.10+ |
| **Lý do chọn** | Hợp bài toán học G1–G9 và phạm vi nhỏ, minh bạch từng dòng code | Chuyển sang khi cần multi-user distributed workflows quy mô lớn |

## 3. G9 · RAG (`R01–R02`, `PE 14`, `PE 15`, `AG 17`)

- **Định nghĩa:** RAG là quy trình **Retrieve → Augment → Generate** trên kho tri thức ngoài (ở đây là 5 file markdown trong `fashion-ai-sales/docs/`, loại trừ `api-contract.md` và tách biệt `submissions/`).
- **Long context vs Retrieval (`PE 14`):** với 5 file nhỏ có thể nhét thẳng vào context, nhưng vẫn chọn **BM25 Retrieval** để: (1) giữ chi phí token/call thấp (cần thiết trên gateway tốn token overhead), (2) giảm bề mặt prompt injection & nhiễu, (3) có `citations` + `chunk_id` + `abstain` tường minh, và (4) dễ mở rộng sang Hybrid Search khi kho tài liệu lớn.
- **Metadata & Conflict resolution (`PE 15`):** mỗi chunk trong `retriever.py` giữ `chunk_id`, `source`, `title`, `section`, `doc_type`, **`updated_date`** (`YYYY-MM-DD`); tie-break ưu tiên tài liệu mới nhất (`prefer_recent`). `policy/AGENT.md` áp dụng quote-first và mẫu từ chối rõ khi `abstain=true`.
- **Stop rule cho agentic RAG (`AG 17`):** dừng khi thu thập được `>= 2` nguồn liên quan cho câu hỏi đa chủ đề hoặc chạm giới hạn `max_turns` / search budget.
- **Groundedness evaluation (`R02`):** `evals/rag_eval.py` (10 câu `evals/rag-tasks.jsonl` → `evals/rag-eval-results.json`) đo **`recall@1`**, **`recall@3`**, **`MRR`**, **`abstention_rate`**, **`abstain_accuracy`**, và kiểm tra đủ `chunk_id + title + updated_date`.
