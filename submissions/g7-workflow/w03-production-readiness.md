# W03 / W04 — Production Readiness & Runbook

## 1. Service Overview
- **Product:** Mini AI Sales & Advisory (`fashion-ai-sales`)
- **Owner:** `BaoDN7` (`GET /api/meta` → `"owner": "BaoDN7"`)
- **Live URL:** `https://l3-ai.dinhnhatbao.com`
- **Host:** `solbase-lan` (`/opt/fashion-ai-sales`) via Docker Compose + Cloudflare Tunnel
- **Deploy Pipeline:** GitHub Actions CI (`ci.yml`: `pytest -v` + `npm run build`) → self-hosted runner deploy (`deploy.yml`) + smoke test `/api/health` and `/api/meta`

## 2. Pinned Versions & Integrity
- **Models:** Pinned in `/opt/fashion-ai-sales/.env` (`FAST_MODEL`, `BALANCED_MODEL`, `FAST_BASE_URL`, `BALANCED_BASE_URL`), exposed via `GET /api/meta`.
- **Prompts:** Versioned `agents/*/AGENT.md` with strict template rendering; every trace logs `template_id`, `version`, and SHA-256 `content_hash`.
- **Tools:** Least-privilege `PermissionGate` + JSON Schema validation + stdio MCP isolation (`USE_MCP_STDIO=true`).

## 3. SLO Targets & Observability (`W04`)
- **Metrics API:** `GET /api/ops/metrics?days=30`
  - `latency_p95_ms <= 15000`
  - `error_rate <= 0.05` (5%)
  - Token usage & estimated USD cost per model (`by_model`, `total_est_cost_usd`, `avg_cost_per_request_usd`) computed from configurable reference rates (`FAST_PRICE_PER_1M_IN/OUT`, `BALANCED_PRICE_PER_1M_IN/OUT`).
  - User feedback positive rate (`POST /api/feedback` + UI buttons `Hữu ích` / `Chưa ổn` under each assistant message).
- **Trace Inspection:** Every chat reply attaches a clickable `trace_id` (`GET /api/traces/{trace_id}`) and live SSE events (`LiveTracePanel`).

## 4. Secrets & Security Review
- Production secrets stay in `/opt/fashion-ai-sales/.env` with mode `600` (`-rw-------`); never committed to Git.
- `redact_secrets()` strips API keys / Bearer tokens from traces, tool results fed back to LLMs, customer replies, and feedback comments.
- Cloudflare Turnstile protects `/api/chat` and `/api/chat/stream` in production (`TURNSTILE_SECRET_KEY`, `VITE_TURNSTILE_SITE_KEY`).
- Prompt injection detection (`HookRunner.detect_prompt_injection`) + indirect injection checks on tool outputs.

## 5. Retry, Timeout & Dead-Letter Policy (`W01`)
- **LLM transient retries:** HTTP `429`/`5xx` only, capped with backoff.
- **Per-worker timeout:** `AGENT_WORKER_TIMEOUT_SECONDS=45`; **overall wall-clock cap:** `AGENT_WALL_CLOCK_SECONDS=90`; **turn cap:** `AGENT_MAX_TURNS=6`; **token cap:** `AGENT_TOKEN_BUDGET=60000`.
- **Acyclic workflow gates (`workflow.py`):** `input_gate → route_confidence_gate (≥ 0.70) → stage_output_gate → fan_in_evaluated`. Any fatal mid-stage failure stops downstream execution immediately and records a structured `dead_letter` payload with CSKH escalation reply.

## 6. Kill Switch Procedure
Use when the upstream LLM gateway fails continuously or outputs regress:
```bash
ssh solbase-lan
sed -i 's/^AGENT_KILL_SWITCH=.*/AGENT_KILL_SWITCH=true/' /opt/fashion-ai-sales/.env
cp /opt/fashion-ai-sales/.env /home/kasperdinh/actions-runner-l3-ai/_work/L3-AI/L3-AI/fashion-ai-sales/.env
cd /home/kasperdinh/actions-runner-l3-ai/_work/L3-AI/L3-AI && docker compose up -d --no-build fashion-api && docker compose restart fashion-web
```
Chat endpoints return `SERVICE_PAUSED` immediately; catalog browsing and cart UI remain available.

## 7. Rollback Procedure
1. Identify the last good commit on `main` (`git log --oneline -n 10`).
2. Revert the bad commit (`git revert <sha>`) and push to `main` so CI runs before `deploy.yml` rebuilds containers.
3. For prompt-only regressions, inspect `template_hash` in `/api/traces/{trace_id}` and revert the affected `agents/*/AGENT.md`.
4. Verify `GET /api/health`, `GET /api/meta`, and `GET /api/ops/metrics` after deploy.
