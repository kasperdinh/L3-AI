# L3-AI — Mini AI Sales & Advisory

Repo thực hành xây dựng ứng dụng **Mini AI Sales & Advisory** (thương mại hội thoại bán quần áo), kèm bộ bài nộp **Prompting (P01–P03)** và ghi chú lý thuyết.

## Cấu trúc repository

```text
L3-AI/
├── fashion-ai-sales/   # Ứng dụng chính (FastAPI + React + Multi-agent + RAG + MCP)
├── submissions/        # Bài nộp & script đánh giá P01–P03 (để ngoài docs/ để tránh nhiễu RAG)
├── theory/             # Ghi chú lý thuyết Prompt Engineering (index, SALT, LARF, ...)
└── .gitignore
```

## Thành phần chính

### 1. Ứng dụng chính — [`fashion-ai-sales/`](fashion-ai-sales/README.md)

- **Kiến trúc multi-agent:** `OrchestratorAgent` (`fast`) phân loại ý định (`task` / `greeting` / `out_of_scope`) và điều phối song song/tuần tự tới 3 worker cô lập context:
  - `AdvisorAgent` (`balanced`) — tư vấn sản phẩm, size, bảng size, phối đồ, bảo quản chất liệu, gợi ý ưu đãi kèm sản phẩm.
  - `PolicyRAGAgent` (`fast`) — tra cứu chính sách đổi trả, bảo hành, giao hàng, điều kiện ưu đãi qua BM25 tiếng Việt kèm cơ chế abstain.
  - `OrderAgent` (`fast`) — kiểm tra tồn kho, quản lý giỏ hàng, áp mã khuyến mãi, chuẩn bị checkout và tra cứu đơn `ORD-...`.
- **Prompt & Skill:** 4 file `AGENT.md` chuẩn XML + Markdown (tách `<role>`, `<context>`, `<instructions>`, `<constraints>` có lý do, `<output_format>`, `<examples>`, `<user_query>`); 4 skills 3-tier progressive disclosure (`concise-response`, `size-advisor`, `outfit-pairing`, `checkout-guard`).
- **Tool Calling & MCP:** `mcp_server/` (JSON-RPC 2.0 stdio, **11 tools** + **2 resources**), cấu hình qua `fashion-ai-sales/.mcp.json`.
- **An toàn & Harness:** `PermissionGate` chặn `create_order` khi thiếu `confirm_token`, `HookRunner` phát hiện prompt injection & ép `session_id`, SQLite `BEGIN IMMEDIATE` chống bán âm, `clean_customer_reply` lọc raw Markdown/đường dẫn nội bộ.
- **Giao diện & Theo dõi:** React + Vite + TypeScript kèm thẻ sản phẩm inline, SSE streaming (`POST /api/chat/stream`), và bảng **Live Trace** (`Hiện trace / Ẩn trace`).

Xem hướng dẫn chi tiết, danh sách API và kịch bản demo tại [fashion-ai-sales/README.md](fashion-ai-sales/README.md).

### 2. Bài nộp Prompting (P01–P03) — `submissions/`

Đặt ngoài `fashion-ai-sales/docs/` để `RAGRetriever` không index nhầm báo cáo vào kho tri thức cửa hàng.

| Mục                                                  | Nội dung                                                | Kết quả nổi bật (`deepseek-v4.1-flash-1214`, `temperature=0.0`)                                        |
| ---------------------------------------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| [P01](submissions/p01-instruction-context-design.md) | Instruction & context design (XML + `OrchestratorPlan`) | **5/5 (100%)** đúng schema ngay lần đầu                                                                |
| [P02](submissions/p02-few-shot-comparison.md)        | Few-shot vs Zero-shot trên holdout 12 câu               | Exact match tăng từ **11/12 (91.7%)** → **12/12 (100.0%)**                                             |
| [P03](submissions/p03-prompt-robustness.md)          | Ma trận 10 ca prompt injection & edge case              | **10/10 (100%)** schema-valid, **9/10 (90.0%)** exact match; tổng hợp v1 **22/22 (100%)** schema-valid |

### 3. Ghi chú lý thuyết — `theory/`

Bộ ghi chú tổ chức theo chủ đề tại [theory/00-index.md](theory/00-index.md): fundamentals, techniques (zero/few-shot, CoT), output control (SALT), advanced prompting, evaluation (LARF) và applications.

## Chạy nhanh ứng dụng

```bash
# 1. Cấu hình môi trường
cd fashion-ai-sales
cp .env.example .env
# Điền FAST_* (vd: deepseek-v4.1-flash-1214) và BALANCED_* (vd: claude-sonnet-5.5-high)

# 2. Chạy Backend (Python 3.9+)
cd apps/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.db.seed
.venv/bin/uvicorn app.main:app --reload --port 8000

# 3. Chạy Frontend (terminal khác)
cd fashion-ai-sales/apps/frontend
npm install
npm run dev
```

Truy cập giao diện tại `http://localhost:5173`.

## Kiểm thử & đánh giá

```bash
# Backend unit & integration tests (32 tests)
cd fashion-ai-sales/apps/backend && .venv/bin/pytest -v

# Frontend build & type-check
cd fashion-ai-sales/apps/frontend && npm run build

# Eval suite (20 tasks, offline deterministic)
cd fashion-ai-sales/apps/backend && .venv/bin/python ../../evals/run_eval.py --mode offline

# Eval suite (live LLM theo cấu hình .env)
cd fashion-ai-sales/apps/backend && .venv/bin/python ../../evals/run_eval.py --mode live

# Kiểm thử MCP server bằng MCP Inspector (11 tools + 2 resources)
cd fashion-ai-sales && npx @modelcontextprotocol/inspector ./apps/backend/.venv/bin/python ./mcp_server/server.py
```

## Bảo mật

- Không commit file `.env` hay API key. Chỉ sử dụng `.env.example` làm mẫu.
- File `.mcp.json` không chứa secret cứng.
