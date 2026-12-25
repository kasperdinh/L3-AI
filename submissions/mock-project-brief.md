# Mock Project Brief — Mini AI Sales & Advisory (`roadmap-x2`)

- **Owner:** Đinh Nhật Bảo (`BaoDN7`) · **Mentor:** Đặng Quốc Nghi
- **Repo:** `https://github.com/kasperdinh/L3-AI` (`fashion-ai-sales/`)

## 1. Ai dùng & giải quyết việc gì?
- **Người dùng mục tiêu:** khách mua lẻ quần áo trực tuyến và người học AI Engineering cần một môi trường thực chiến gọn nhẹ để áp dụng toàn bộ **G1–G9**.
- **Bài toán:** khách thường hỏi tự nhiên và trộn nhiều ý định (*số đo/size + chất liệu/bảo quản + chính sách đổi trả + thao tác giỏ hàng/mã giảm giá*). Chatbot thuần dễ bịa giá/tồn kho hoặc tự ý chốt đơn; form lọc truyền thống lại cứng nhắc.
- **Giải pháp:** ứng dụng web hội thoại **Mini AI Sales & Advisory** trả lời bám dữ liệu thật (SQLite catalog + BM25 docs), render thẻ sản phẩm tương tác inline, và yêu cầu người dùng bấm xác nhận trước khi tạo đơn hàng.

## 2. Cách làm đơn giản nhất đủ dùng
- **Backend:** FastAPI + SQLite (`BEGIN IMMEDIATE` chống bán âm) + harness tự viết Python 3.9 (ít dependency, minh bạch từng dòng code).
- **Frontend:** React + Vite + TypeScript + SSE `LiveTracePanel` để quan sát trực tiếp mọi bước của agent.
- **Multi-agent tối giản:** `orchestrator` (`fast`, ưu tiên heuristic routing) → `advisor` (`balanced`) || `policy` (`fast`) → `order` (`fast`).
- **Skill 3-tier:** `concise-response`, `size-advisor`, `outfit-pairing`, `checkout-guard`.
- **MCP & RAG:** JSON-RPC 2.0 stdio server (`11 tools`, `2 resources`) + BM25 tiếng Việt trên 5 tài liệu `docs/` kèm abstain gating.
- **An toàn & Vận hành:** `PermissionGate` (chặn `create_order` thiếu `confirm_token`), `redact_secrets()`, `idempotency_key`, `wall_clock_limit`, `NO_PROGRESS_DETECTED`, `AGENT_KILL_SWITCH`, và bộ eval tự động (`pytest`, `run_eval.py`, `skill_eval.py`, `tool_eval.py`, `rag_eval.py`, `effort_sweep.py`).

## 3. Phạm vi không làm (giữ project gọn)
- Không tích hợp cổng thanh toán thật, không xây Vector DB / microservices / Kubernetes, không thêm GitHub Actions CI.
