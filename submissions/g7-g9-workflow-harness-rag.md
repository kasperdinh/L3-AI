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

Xem tài liệu đầy đủ (pipeline Mermaid, Concept/Definition/Apply when/Case study R01 & R02, bảng `PE 15`, Long Context vs Retrieval `PE 14`, stop rule `AG 17` và số liệu đánh giá tách 2 tầng) tại `submissions/g9-rag.md`, 3 câu trả lời có trích nguồn tại `submissions/r01-rag-examples.json`, và kết quả đánh giá `10/10` tại `fashion-ai-sales/evals/rag-eval-results.json`.
