# W03 / W04: Production Readiness & Runbook

## 1. Tổng quan dịch vụ
- **Sản phẩm:** Mini AI Sales & Advisory (`fashion-ai-sales`)
- **Owner:** `BaoDN7` (`GET /api/meta` -> `"owner": "BaoDN7"`)
- **Live URL:** `https://l3-ai.dinhnhatbao.com`
- **Hạ tầng:** Linux hosting (`/opt/fashion-ai-sales`), Docker Compose, Cloudflare Tunnel
- **CI/CD:** `ci.yml` (hygiene/syntax, pytest + G1-G9 offline evals, strict TS + Vite build, Docker image build check) -> `deploy.yml` (SQLite pre-deploy backup giữ 5 bản gần nhất, tag rollback image, smoke test `/api/health`, `/api/meta`, `/api/ops/metrics`, tự rollback nếu verify lỗi).

## 2. Ghim phiên bản
- **Models:** ghim trong `/opt/fashion-ai-sales/.env` (`FAST_MODEL`, `BALANCED_MODEL`, `FAST_BASE_URL`, `BALANCED_BASE_URL`), công khai qua `GET /api/meta`.
- **Prompts:** `agents/*/AGENT.md` có strict render; mỗi trace ghi `template_id`, `version`, và SHA-256 `content_hash`.
- **Tools:** `PermissionGate`, JSON Schema validation, và stdio MCP (`USE_MCP_STDIO=true`).

## 3. SLO & Observability (`W04`)
- **Metrics API:** `GET /api/ops/metrics?days=30`
  - `latency_p95_ms <= 15000`
  - `error_rate <= 0.05` (5%)
  - Chi phí ước tính USD theo model (`by_model`, `total_est_cost_usd`, `avg_cost_per_request_usd`) từ `FAST_PRICE_PER_1M_IN/OUT`, `BALANCED_PRICE_PER_1M_IN/OUT`.
  - Tỷ lệ góp ý tích cực từ `POST /api/feedback` (nút `Hữu ích` / `Chưa ổn` dưới mỗi phản hồi).
- **Trace:** mỗi câu trả lời gắn `trace_id` (`GET /api/traces/{trace_id}`) và stream SSE (`LiveTracePanel`).
- **Workflow eval:** `fashion-ai-sales/evals/suites/g7_workflow.py` -> `fashion-ai-sales/evals/reports/g7-workflow.json`.

## 4. Secrets & Security
- Secrets nằm tại `/opt/fashion-ai-sales/.env` (`chmod 600`), không commit vào git.
- `redact_secrets()` che API key và Bearer token trong trace, tool payload gửi LLM, câu trả lời và ghi chú feedback.
- Cloudflare Turnstile bảo vệ `/api/chat` và `/api/chat/stream`.
- `HookRunner.detect_prompt_injection()` quét cả input người dùng lẫn dữ liệu tool trả về.

## 5. Retry, Timeout & Dead-Letter (`W01`)
- Retry LLM chỉ cho `429`/`5xx`, có backoff.
- Giới hạn: `AGENT_WORKER_TIMEOUT_SECONDS=45`, `AGENT_WALL_CLOCK_SECONDS=90`, `AGENT_MAX_TURNS=6`, `AGENT_TOKEN_BUDGET=60000`.
- Pipeline không chu trình (`workflow.py`): `input_gate -> route_confidence_gate (>= 0.70) -> stage_output_gate -> fan_in_evaluated`. Lỗi fatal giữa chừng dừng ngay nhánh sau, ghi `dead_letter` và chuyển CSKH.

## 6. Kill Switch
Dùng khi gateway lỗi liên tục hoặc phản hồi suy giảm:
```bash
ssh <hosting-server>
sed -i 's/^AGENT_KILL_SWITCH=.*/AGENT_KILL_SWITCH=true/' /opt/fashion-ai-sales/.env
cp /opt/fashion-ai-sales/.env <deploy-workdir>/fashion-ai-sales/.env
cd <deploy-workdir> && docker compose up -d --no-build fashion-api && docker compose restart fashion-web
```
Chat trả `SERVICE_PAUSED`; danh mục và giỏ hàng vẫn hoạt động.

## 7. Rollback
1. Tìm commit ổn định gần nhất (`git log --oneline -n 10`).
2. Chạy `git revert <sha>` và push lên `main` để CI kiểm tra trước khi `deploy.yml` build lại.
3. Với lỗi prompt, tra `template_hash` trong `/api/traces/{trace_id}` rồi revert `agents/*/AGENT.md`.
4. Kiểm tra `GET /api/health`, `GET /api/meta`, và `GET /api/ops/metrics`.
