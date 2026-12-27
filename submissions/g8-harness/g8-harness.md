# G8: Harness (`H01`, `H02`, `AG 18`)

## 1. Concept (`DoD #1`)
- **`H01` (Agent harness basics):** *the runtime around the model*, lớp chương trình bọc quanh model để biến một lần gọi LLM thành vòng lặp công cụ có quyền, giới hạn và ghi vết.
- **`H02` (Running skills inside a harness):** *how a skill comes alive in a harness*. Skill là tệp tĩnh; harness quét, đưa mô tả vào context, nạp `SKILL.md` theo nhu cầu và cấp tool để hướng dẫn chạy.

## 2. Definition (`DoD #2`)
Harness điều phối mọi thứ xung quanh model. Model đề xuất hành động; harness quyết định cách gửi prompt, tool nào được phép chạy, giới hạn nào không được vượt qua và log những gì xảy ra. Vai trò này giống **test harness** (driver, stubs, runner, reporter) bọc quanh hệ thống cần test:
- **Agent harness** chạy agent phục vụ thật (`fashion-ai-sales`).
- **Evaluation harness** chạy lặp trên tập kiểm thử để chấm điểm (`evals/run_all.py`, `evals/suites/g4_agent_e2e.py`, `evals/suites/g7_workflow.py`, `evals/suites/g8_harness.py`).

Cách harness tìm, nạp và chạy skill:
1. **Discover (Tier 1):** quét `skills/`, đưa `name` và `description` vào `<available_skills>`.
2. **Load (Tier 2):** model gọi `load_skill` (hoặc người dùng gõ `/ten-skill`); harness nạp thân `SKILL.md` và ghi `skill_invoked`.
3. **Run (Tier 3):** model gọi `read_skill_resource` (khóa trong `references/` và `assets/`) và các tool sẵn có; ghi `skill_resource_read`.

## 3. Tám thành phần & ranh giới Model vs Harness (`H01`)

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

| Phần việc | Model đề xuất | Harness thực thi |
| --- | --- | --- |
| Lập kế hoạch & routing | JSON `OrchestratorPlan` (`intent`, `workers`) | Validate Pydantic, kiểm confidence gate |
| Gọi công cụ | `tool_use` kèm arguments | `schema_validator.py`, `PermissionGate`, `mcp_client.py` |
| Quyền & bảo mật | Không tự quyết quyền | Chặn `TOOL_NOT_ALLOWED`, `CONFIRM_REQUIRED`, `UNKNOWN_TOOL`, `SKILL_RESOURCE_ERROR`; chạy `redact_secrets()` |
| Giới hạn vòng lặp | Trả `stop_reason` (`end_turn`, `tool_use`, `max_tokens`) | `max_turns=6`, `token_budget=60000`, `worker_timeout=45s`, `wall_clock=90s`, chặn lặp lỗi |
| Ghi vết & bộ nhớ | Đề nghị lưu sở thích | Ghi SQLite `traces` (`trace_id`, token, latency, hash prompt), `session_states`, `user_memories` |

### Cấu hình quyền & giới hạn đã thử (`submissions/g8-harness/h01-h02-harness-logs.json`)
- Giới hạn: `max_turns=6`, `max_history_messages=12`, `token_budget_per_run=60000`, `worker_timeout_seconds=45`, `wall_clock_limit_seconds=90`, `kill_switch_enabled=false`, `use_mcp_stdio=true`.
- Ma trận `PermissionGate`:
  - `advisor` gọi `search_catalog` -> `allow` (`ALLOWED`)
  - `advisor` gọi `cart_upsert` -> `deny` (`TOOL_NOT_ALLOWED`)
  - `order` gọi `create_order` (ngoài allowlist) -> `deny` (`TOOL_NOT_ALLOWED`)
  - `create_order` (dù tạm nằm trong allowlist nhưng `allow_order_creation=false`) -> `deny` (`CONFIRM_REQUIRED`)
  - `drop_database` -> `deny` (`UNKNOWN_TOOL`)
- Trace thật: `order` gọi `get_cart` (`is_error=false`) và bị chặn khi gọi `create_order` (`TOOL_NOT_ALLOWED`).

## 4. Ba mức nạp skill & lần log debug (`H02`)

```mermaid
flowchart LR
    T1["Tier 1: Startup scan<br/>name + description -> <available_skills>"] --> M["Model matches task<br/>by description"]
    M --> T2["Tier 2: Load SKILL.md<br/>load_skill -> skill_invoked"]
    T2 --> T3["Tier 3: On-demand resource<br/>read_skill_resource -> skill_resource_read"]
```

Khi skill chạy sai, kiểm 3 mốc log trong `submissions/g8-harness/h01-h02-harness-logs.json`:
1. **Tier 1 (được tìm thấy?):** kiểm `tier_1_discovery.available_skills_xml`. Thiếu tên thì xem lại frontmatter `SKILL.md`.
2. **Tier 2 (được chọn & nạp?):** tìm `skill_invoked`. Gọi sai tên sẽ ra `schema_error` trên `load_skill` (ca `nonexistent-skill`).
3. **Tier 3 (đọc tài nguyên & đủ quyền?):** tìm `skill_resource_read`. Đường dẫn ngoài `references/` hoặc `assets/` bị chặn `permission_denied` (`SKILL_RESOURCE_ERROR`, ca `../secret.txt`).

## 5. Situation to Apply (`DoD #3`)
- **Khi nào cần harness:** mọi tác vụ vượt quá 1 lượt hỏi-đáp (cần gọi tool, lặp nhiều bước, kiểm quyền, chặn chi phí/vòng lặp, lưu trạng thái, ghi trace).
- **Khi nào đóng gói thành skill:** khi có quy trình lặp lại của team (tư vấn size, kiểm checkout, triage, sinh test case). Cần chắc chắn harness cấp đủ tool và quyền mà skill dựa vào.

## 6. Case Study (`DoD #4`)
- **`H01`:** *Claude Code* là harness cho lập trình (file, shell, hỏi quyền); vòng lặp Python quanh Messages API kèm Jira/Splunk là harness cho bug triage. Trong cả hai ca, harness kiểm soát vòng lặp `stop_reason`, thực thi tool, chính sách allow/deny, giới hạn và trace. Trên `fashion-ai-sales`, `OrchestratorRuntime` và `SalesMCPClient` chặn `create_order` cho đến khi người dùng bấm nút xác nhận.
- **`H02`:** skill *test-case-design* chạy được trong Claude Code nhờ có file và shell tool; đưa sang harness thiếu shell thì script không chạy được. Trên `fashion-ai-sales`, `size-advisor` và `checkout-guard` chỉ đọc `references/`/`assets/` và gọi MCP read tool; harness không cấp shell tool nên không thể chạy lệnh tùy ý.

## 7. Harness tự viết vs Framework sẵn (`DoD #5 / AG 18`)

| Trục | Harness tự viết (`fashion-ai-sales`) | Claude Agent SDK | LangGraph |
| --- | --- | --- | --- |
| **Persistence** | SQLite `session_states`, `user_memories`, `traces` | Session state gọn cho CLI/SDK | Checkpoint graph, time-travel cho hệ phân tán |
| **Approvals (HITL)** | `PermissionGate` + `confirm_token` trên UI | Hook permission/approval có sẵn | Interrupt/resume trên node |
| **Tracing** | SSE `LiveTracePanel` + SQLite JSON kèm `template_hash` và chi phí USD | Event hook & transcript tích hợp | Tích hợp sâu LangSmith / OTel |
| **Sandbox** | Cô lập tool qua stdio MCP, không cấp shell, khóa `references/` & `assets/` | Policy & sandbox OS/container | Không có OS sandbox sẵn, tự ghép bên ngoài |
| **Phù hợp** | Gọn, Python 3.9+, minh bạch từng dòng | Nhanh với Claude tooling | Phù hợp multi-user distributed graph |

**Lý do chọn:** Dự án chạy 1 node Docker với 4 agent và SQLite, nên tự viết giữ quyền kiểm soát toàn bộ rule, hash prompt và trace mà không thêm hạ tầng. Sẽ chuyển sang LangGraph hoặc Claude Agent SDK khi cần phân tán nhiều worker node, time-travel checkpoint dài ngày, hoặc sandbox chạy mã động.

## 8. Bằng chứng
- Script: `fashion-ai-sales/evals/suites/g8_harness.py`
- Log thật: [h01-h02-harness-logs.json](h01-h02-harness-logs.json)
- Code harness: `fashion-ai-sales/apps/backend/app/harness/`
