# Project Brief: Mini AI Sales & Advisory

- **Owner:** Đinh Nhật Bảo (`BaoDN7`) | **Mentor:** Đặng Quốc Nghi
- **Repository:** `https://github.com/kasperdinh/L3-AI` (`fashion-ai-sales/`)
- **Live URL:** `https://l3-ai.dinhnhatbao.com` (Docker Compose on Linux hosting, CI/CD via `ci.yml` and `deploy.yml`)

## 1. Users and Problem
- **Users:** Online apparel shoppers and AI engineering learners applying `G1–G9` in one working system.
- **Problem:** Shoppers write free-form, mixed-intent queries (sizing, fabrics, return policy, cart actions, promo codes). Plain chatbots invent prices or stock and may place unwanted orders, while rigid filters slow down discovery.
- **Solution:** **Mini AI Sales & Advisory**, a conversational web store that answers from SQLite catalog data and BM25 store docs, renders inline product cards, and requires an explicit user click before creating any order.

## 2. Minimal Architecture
- **Backend:** FastAPI, SQLite (`BEGIN IMMEDIATE` prevents overselling), and a custom Python 3.9+ harness.
- **Frontend:** React, Vite, TypeScript, inline feedback controls (`POST /api/feedback`), and SSE `LiveTracePanel`.
- **Multi-agent:** `OrchestratorRuntime` (`fast`, heuristic-first routing) runs `AdvisorAgent` (`balanced`) and `PolicyRAGAgent` (`fast`) in parallel, then `OrderAgent` (`fast`) sequentially.
- **Skills (3-tier):** `concise-response`, `size-advisor`, `outfit-pairing`, `checkout-guard`.
- **MCP & RAG:** `sales-mcp` JSON-RPC 2.0 stdio server (`11` tools, `2` resources) and Vietnamese BM25 `RAGRetriever` over 5 `docs/` files with abstain gating.
- **Safety & Operations:** `PermissionGate`, `redact_secrets()`, `idempotency_key`, workflow gates and escalation, `AGENT_KILL_SWITCH`, Cloudflare Turnstile, `GET /api/ops/metrics` (estimated cost and SLO tracking), `50` pytest tests, and `fashion-ai-sales/evals/run_all.py`.

## 3. Out of Scope
- Real payment gateway integration, vector databases, microservices, and Kubernetes.
