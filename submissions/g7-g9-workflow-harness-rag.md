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

Xem tài liệu đầy đủ (sơ đồ 8 thành phần, Concept/Definition/Apply when/Case study, bảng `AG 18` đủ 4 trục Persistence/Approvals/Tracing/Sandbox) tại `submissions/g8-harness.md` và log chạy thật tại `submissions/h01-h02-harness-logs.json` (tạo bởi `fashion-ai-sales/evals/harness_eval.py`).

## 3. G9 · RAG (`R01–R02`, `PE 14`, `PE 15`, `AG 17`)

- **Định nghĩa:** RAG là quy trình **Retrieve → Augment → Generate** trên kho tri thức ngoài (ở đây là 5 file markdown trong `fashion-ai-sales/docs/`, loại trừ `api-contract.md` và tách biệt `submissions/`).
- **Long context vs Retrieval (`PE 14`):** với 5 file nhỏ có thể nhét thẳng vào context, nhưng vẫn chọn **BM25 Retrieval** để: (1) giữ chi phí token/call thấp (cần thiết trên gateway tốn token overhead), (2) giảm bề mặt prompt injection & nhiễu, (3) có `citations` + `chunk_id` + `abstain` tường minh, và (4) dễ mở rộng sang Hybrid Search khi kho tài liệu lớn.
- **Metadata & Conflict resolution (`PE 15`):** mỗi chunk trong `retriever.py` giữ `chunk_id`, `source`, `title`, `section`, `doc_type`, **`updated_date`** (`YYYY-MM-DD`); tie-break ưu tiên tài liệu mới nhất (`prefer_recent`). `policy/AGENT.md` áp dụng quote-first và mẫu từ chối rõ khi `abstain=true`.
- **Stop rule cho agentic RAG (`AG 17`):** dừng khi thu thập được `>= 2` nguồn liên quan cho câu hỏi đa chủ đề hoặc chạm giới hạn `max_turns` / search budget.
- **Groundedness evaluation (`R02`):** `evals/rag_eval.py` (10 câu `evals/rag-tasks.jsonl` → `evals/rag-eval-results.json`) đo **`recall@1`**, **`recall@3`**, **`MRR`**, **`abstention_rate`**, **`abstain_accuracy`**, và kiểm tra đủ `chunk_id + title + updated_date`.
