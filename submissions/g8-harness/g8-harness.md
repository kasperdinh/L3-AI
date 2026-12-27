# G8 · Harness (`H01`, `H02`, `AG 18`)

## 1. Concept (`DoD #1`)
- **`H01` — Agent harness basics:** *the runtime around the model* (chương trình bao quanh model để biến một lần gọi LLM đơn lẻ thành vòng lặp công cụ an toàn, có quyền, giới hạn và ghi vết).
- **`H02` — Running skills inside a harness:** *how a skill comes alive in a harness* (skill chỉ là các tệp tĩnh; harness quét, giới thiệu mô tả, nạp `SKILL.md` theo nhu cầu và cấp tool để hướng dẫn chạy được).

## 2. Definition (`DoD #2`)
Harness là lớp code điều phối nằm quanh model. Model là phần suy luận và đề xuất hành động; harness quyết định cách yêu cầu được gửi đi, tool nào được phép chạy, giới hạn nào không được vượt qua và toàn bộ bước nào được ghi lại. Giống **test harness** (driver + stubs + runner + reporter) bọc quanh hệ thống cần kiểm thử:
- **Agent harness** chạy agent trong công việc thật (phục vụ khách ở `fashion-ai-sales`).
- **Evaluation harness** chạy agent lặp lại trên tập kiểm thử để chấm điểm (`evals/run_all.py`, `evals/suites/g4_agent_e2e.py`, `evals/suites/g7_workflow.py`, `evals/suites/g8_harness.py`).

Cách harness **tìm, nạp và chạy một skill**:
1. **Discover (Tier 1):** lúc khởi động, quét thư mục `skills/`, đọc frontmatter (`name`, `description`) và đưa vào khối `<available_skills>` trong system prompt.
2. **Load (Tier 2):** khi tác vụ khớp mô tả, model gọi `load_skill` (hoặc người dùng gõ `/ten-skill`); harness nạp thân `SKILL.md` và ghi `skill_invoked`.
3. **Run (Tier 3):** khi cần tài liệu sâu hoặc script phụ trợ, model gọi `read_skill_resource` (khóa trong `references/` và `assets/`) và các tool mà harness cấp; ghi `skill_resource_read`.

## 3. Kiến trúc 8 thành phần & Tách bạch Model vs Harness (`H01`)

```mermaid
flowchart LR
    CM["Context manager<br/>context.py"] --> LC["Loop controller<br/>orchestrator.py / runtime.py"]
    SL["Skill loader (3-tier)<br/>loader.py"] --> CM
    LC -->|"system + messages + tools"| LLM["LLM Model<br/>(proposes text / tool_use)"]
    LLM -->|"stop_reason"| LC
    LC --> PH["Permissions + hooks<br/>permissions.py / hooks.py"]
    PH -->|"allow / deny"| TE["Tool registry + executor<br/>mcp_client.py / schema_validator.py"]
    TE -->|"real result"| CM
    LIM["Limits<br/>max_turns / budget / timeout"] -.-> LC
    SM["State + memory<br/>repository.py (SQLite)"] <--> TE
    TR["Tracer<br/>LiveTracePanel + traces table"] <--> LC
```

| Phần việc | Model đề xuất | Harness thực thi & cưỡng chế |
| --- | --- | --- |
| Lập kế hoạch & định tuyến | Trả JSON `OrchestratorPlan` (`intent`, `workers`) | Validate schema bằng Pydantic, kiểm confidence gate |
| Gọi công cụ | Đề xuất `tool_use` kèm arguments | `schema_validator.py` kiểm kiểu, `PermissionGate` kiểm allowlist & `confirm_token`, `mcp_client.py` chạy tool thật |
| Quyền & an toàn | Không tự quyết được quyền | Chặn `TOOL_NOT_ALLOWED`, `CONFIRM_REQUIRED`, `UNKNOWN_TOOL`, `SKILL_RESOURCE_ERROR`; `redact_secrets()` che secret |
| Giới hạn vòng lặp | Dừng theo `stop_reason` (`end_turn`, `tool_use`, `max_tokens`) | `max_turns=6`, `token_budget=60000`, `worker_timeout=45s`, `wall_clock=90s`, phát hiện lặp vô tiến triển |
| Ghi vết & bộ nhớ | Đề nghị lưu sở thích | Ghi SQLite `traces` (`trace_id`, token, latency, hash prompt) và `session_states` / `user_memories` |

### Cấu hình quyền & giới hạn đã thử (`submissions/g8-harness/h01-h02-harness-logs.json`)
- **Giới hạn runtime:** `max_turns=6`, `max_history_messages=12`, `token_budget_per_run=60000`, `worker_timeout_seconds=45`, `wall_clock_limit_seconds=90`, `kill_switch_enabled=false`, `use_mcp_stdio=true`.
- **Kết quả kiểm thử `PermissionGate`:**
  - `advisor` gọi `search_catalog` → `allow` (`ALLOWED`)
  - `advisor` gọi `cart_upsert` (vượt allowlist) → `deny` (`TOOL_NOT_ALLOWED`)
  - `order` gọi `create_order` (ngoài allowlist) → `deny` (`TOOL_NOT_ALLOWED`)
  - `create_order` (ngay cả khi tạm thêm vào allowlist nhưng `allow_order_creation=false`) → `deny` (`CONFIRM_REQUIRED`)
  - Gọi `drop_database` → `deny` (`UNKNOWN_TOOL`)
- **Trace runtime thật:** worker `order` vừa gọi `get_cart` (được chạy, `is_error=false`) vừa gọi `create_order` (`permission_denied`, `TOOL_NOT_ALLOWED` — 2 lớp chặn phòng thủ chiều sâu).

## 4. Ba mức nạp Skill & Cách lần log debug (`H02`)

```mermaid
flowchart LR
    T1["Tier 1: Startup scan<br/>name + description -> <available_skills>"] --> M["Model matches task<br/>by description"]
    M --> T2["Tier 2: Load SKILL.md<br/>load_skill -> skill_invoked"]
    T2 --> T3["Tier 3: On-demand resource<br/>read_skill_resource -> skill_resource_read"]
```

Khi một skill chạy sai hoặc không kích hoạt, lần theo 3 mốc log trong `submissions/g8-harness/h01-h02-harness-logs.json`:
1. **Có được tìm thấy không (Tier 1)?** Kiểm `tier_1_discovery.available_skills_xml`. Nếu thiếu tên skill, kiểm tra lại frontmatter `SKILL.md` và quy tắc thư mục.
2. **Có được chọn & nạp không (Tier 2)?** Tìm sự kiện `skill_invoked` (với `mode: "model"` hoặc `"user"`). Nếu model gọi sai tên skill, log ghi `schema_error` trên `load_skill` (như ca `nonexistent-skill` trong log debug).
3. **Có đọc đúng tài nguyên & đủ quyền không (Tier 3)?** Tìm `skill_resource_read`. Nếu đường dẫn vượt ra ngoài `references/` hoặc `assets/` (như ca `../secret.txt`), harness chặn bằng `permission_denied` (`SKILL_RESOURCE_ERROR`).

## 5. Situation to Apply (`DoD #3`)
- **Khi nào cần harness:** mọi lúc model phải làm nhiều hơn một lượt hỏi-đáp đơn lẻ — cần gọi tool thật, lặp nhiều bước, kiểm quyền, chặn chi phí/vòng lặp vô hạn, lưu trạng thái hoặc ghi trace để audit. Nếu chỉ cần tóm tắt một đoạn văn ngắn một lần thì không cần harness phức tạp.
- **Khi nào đóng gói thành skill chạy trong harness:** khi có quy trình lặp lại của team (tư vấn size, kiểm tra điều kiện checkout, phân loại bug, sinh test case) muốn tái sử dụng cho nhiều agent. Trước khi đóng gói phải xác nhận harness có cấp đủ tool/quyền mà skill cần (skill không thể vượt quyền policy của harness).

## 6. Case Study Walkthrough (`DoD #4`)

### `H01` — Agent harness basics
- **Case chuẩn:** *Claude Code* là harness cho tác vụ lập trình (cấp đọc/ghi file, shell, quyền hỏi người dùng); một vòng lặp Python quanh Messages API tích hợp tool Jira và Splunk là harness cho bug triage. Trong cả hai case, **harness kiểm soát**: vòng lặp theo `stop_reason`, validate & thực thi tool, chính sách allow/deny, giới hạn lượt/thời gian/token và log toàn bộ trace.
- **Ánh xạ `fashion-ai-sales`:** `OrchestratorRuntime` + `SalesMCPClient` đóng vai trò tương tự. Model `order` chỉ đề xuất `create_order`, còn harness mới là nơi quyết định chặn (`CONFIRM_REQUIRED`) cho đến khi khách bấm nút xác nhận thật trên UI.

### `H02` — Running skills inside a harness
- **Case chuẩn:** một skill *test-case-design* chạy tốt trong Claude Code vì harness cấp cả quyền đọc file và chạy shell script; nếu đem cùng skill đó sang một harness không có tool shell thì script kèm theo không thể chạy. Harness quyết định tập tool thực sự khả dụng và mức quyền trần của skill.
- **Ánh xạ `fashion-ai-sales`:** `size-advisor` và `checkout-guard` chạy được trong `OrchestratorRuntime` vì harness cấp `load_skill`, `read_skill_resource`, `recommend_size` và các MCP read tool. Harness cố tình **không** cấp tool shell, nên skill không thể chạy lệnh hệ thống tùy ý và cũng bị chặn khi đọc path ngoài `references/` hoặc `assets/`.

## 7. So sánh Harness tự viết vs Framework sẵn (`DoD #5 / AG 18`)

| Trục đánh giá | Harness tự viết (`fashion-ai-sales`) | Claude Agent SDK | LangGraph |
| --- | --- | --- | --- |
| **Persistence** | SQLite `session_states`, `user_memories`, `traces` (đủ cho single-node homelab, dễ inspect) | Session state gọn nhẹ, thiên về agent CLI/SDK | Checkpoint graph mạnh, hỗ trợ resume & time-travel cho workflow phân tán |
| **Approvals (HITL)** | `PermissionGate` + `confirm_token` UI rõ ràng, kiểm soát chặt thao tác thanh toán | Hook permission/tool approval tích hợp sẵn | Interrupt/resume built-in trên node graph |
| **Tracing** | SSE `LiveTracePanel` + SQLite JSON kèm `template_hash` và chi phí USD theo model (không tốn infra ngoài) | Hook event & transcript tích hợp | Tích hợp sâu LangSmith / OpenTelemetry |
| **Sandbox** | Cô lập tool qua stdio MCP (`USE_MCP_STDIO=true`), không cấp shell tool, khóa đọc tài nguyên trong `references/` & `assets/` | Tool execution policy & sandbox cấp OS/container tùy cấu hình | Không tự có OS sandbox; phải tự ghép container/worker sandbox bên ngoài |
| **Chi phí / Phù hợp** | Nhỏ gọn, ít dependency, chạy tốt trên Python 3.9+, minh bạch từng dòng code | Hợp khi muốn nhanh với Claude tooling & coding workflow | Hợp khi multi-user/distributed graph lớn |

**Lý do chọn:** Dự án ưu tiên hiểu sâu cơ chế harness ở quy mô `fashion-ai-sales` (1 node Docker, SQLite, 4 agent, Python 3.9–3.11) nên vòng lặp tự viết giúp kiểm soát 100% quyền, prompt hash, tracing và không phát sinh phụ thuộc hạ tầng. **Ngưỡng chuyển đổi:** nếu cần phân tán nhiều worker node, resume workflow dài ngày (time-travel checkpoint) hoặc chạy mã do AI sinh trong container sandbox động, sẽ chuyển sang LangGraph hoặc Claude Agent SDK.

## 8. Bằng chứng kèm theo
- Script tái lập: `fashion-ai-sales/evals/suites/g8_harness.py`
- Log thật (`H01` quyền/giới hạn + `H02` 3 mức nạp & debug lỗi): `submissions/g8-harness/h01-h02-harness-logs.json`
- Source code harness: `fashion-ai-sales/apps/backend/app/harness/`
