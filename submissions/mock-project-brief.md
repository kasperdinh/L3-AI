# Mock Project Brief: Mini AI Sales & Advisory (`roadmap-x2`)

- **Owner:** Đinh Nhật Bảo (`BaoDN7`) | **Mentor:** Đặng Quốc Nghi
- **Repo:** `https://github.com/kasperdinh/L3-AI` (`fashion-ai-sales/`)
- **Live:** `https://l3-ai.dinhnhatbao.com` (Docker Compose trên `solbase-lan`, CI/CD qua `ci.yml` và `deploy.yml`)

## 1. Người dùng và bài toán
- **Người dùng:** khách mua quần áo trực tuyến và người học AI Engineering cần dự án gọn để áp dụng `G1–G9`.
- **Bài toán:** khách hỏi tự nhiên và trộn nhiều ý (*số đo, chất liệu, đổi trả, giỏ hàng, mã giảm giá*). Chatbot thuần dễ bịa giá/tồn kho hoặc tự tạo đơn; bộ lọc cứng thì khó dùng.
- **Giải pháp:** web chat **Mini AI Sales & Advisory** trả lời bám SQLite catalog và tài liệu BM25, hiển thị thẻ sản phẩm inline, và bắt buộc người dùng bấm xác nhận trước khi tạo đơn.

## 2. Kiến trúc tối giản
- **Backend:** FastAPI, SQLite (`BEGIN IMMEDIATE` chống bán âm), harness tự viết tương thích Python 3.9+.
- **Frontend:** React, Vite, TypeScript, nút góp ý `Hữu ích`/`Chưa ổn`, và SSE `LiveTracePanel`.
- **Multi-agent:** `orchestrator` (`fast`, ưu tiên heuristic routing) gọi song song `advisor` (`balanced`) || `policy` (`fast`), sau đó `order` (`fast`).
- **Skills (3 mức):** `concise-response`, `size-advisor`, `outfit-pairing`, `checkout-guard`.
- **MCP & RAG:** JSON-RPC 2.0 stdio server (`11` tools, `2` resources) và BM25 tiếng Việt trên 5 tài liệu `docs/` có abstain gating.
- **An toàn & Vận hành:** `PermissionGate`, `redact_secrets()`, `idempotency_key`, workflow gates/escalate, `AGENT_KILL_SWITCH`, Turnstile, `/api/ops/metrics` (báo cáo chi phí & SLO), `50` pytest, và runner `fashion-ai-sales/evals/run_all.py`.

## 3. Ngoài phạm vi
- Không tích hợp cổng thanh toán thật, Vector DB, microservices, hoặc Kubernetes.
