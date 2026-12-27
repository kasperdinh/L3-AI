# G3: Tool Calling, MCP Architecture & Threat Model (`T01–T03`)

## 1. Host, Client, Server & Primitives (`T02`)
- **Host:** `OrchestratorRuntime` (`fashion-ai-sales/apps/backend/app/harness/orchestrator.py`).
- **Client:** `SalesMCPClient` (`fashion-ai-sales/apps/backend/app/harness/mcp_client.py`), JSON-RPC 2.0 qua stdio (có chế độ in-process cho test).
- **Server:** `fashion-ai-sales/mcp_server/server.py` (`sales-mcp`, khai báo tại `fashion-ai-sales/.mcp.json`, không hardcode secret).

| Primitive | Mục đích | Trong `sales-mcp` |
| --- | --- | --- |
| **Tools** | Hành động đọc/ghi do model gọi | `11` tools (`7` read, `4` write có `idempotency_key`) |
| **Resources** | Dữ liệu chỉ đọc theo URI | `sales://promos`, `sales://size-guide` |
| **Prompts** | Mẫu chỉ dẫn tái sử dụng | Quản lý tập trung tại `agents/*/AGENT.md` |

- **Transport:** chọn **`stdio`** cho máy local (không mở port, test trực tiếp qua MCP Inspector). Chuyển sang **Streamable HTTP** khi nhiều client dùng chung server từ xa, cần scale ngang hoặc OAuth/SSO.

## 2. Schema & Error Handling (`T01`, `AG 03`, `AG 04`, `PE 11`)
- Mỗi tool khai báo `inputSchema` chặt (`required`, `type`, `enum`, `minimum`); `validate_tool_arguments()` kiểm tra trước khi chạy.
- `tool_result` gắn đúng `tool_call_id` và gộp các block liên tiếp trong `AnthropicAdapter`.
- Lỗi tool trả `is_error=True` kèm `code` và `message` sửa được (`SCHEMA_VALIDATION_ERROR`, `SKU_NOT_FOUND`, `CONFIRM_REQUIRED`).
- Cả 4 write tool (`cart_upsert`, `apply_promo`, `prepare_checkout`, `create_order`) có `idempotency_key` chống lặp tác dụng phụ khi retry.
- `compact_tool_result_for_llm()` rút gọn payload catalog gửi lại LLM; giữ `tool_choice="auto"`.

## 3. Threat Model & Ma trận quyền (`T03`)

| Rủi ro | Bề mặt tấn công | Kiểm soát bằng code |
| --- | --- | --- |
| Tự tạo đơn không phép | Injection ép gọi `create_order` | `PermissionGate`: **DENY** (`CONFIRM_REQUIRED`) khi thiếu `confirm_token` |
| Gọi tool vượt vai trò | `advisor` gọi tool ghi giỏ hàng | `PermissionGate`: **DENY** (`TOOL_NOT_ALLOWED`) theo allowlist |
| Lộ secret vào trace/reply | Exception hoặc tool trả `sk-...` | `redact_secrets()` che trước khi emit, lưu DB, gửi LLM và trả khách |
| Giả mạo `session_id` | Model truyền session khác | `HookRunner.validate_pre_tool()` ghi đè bằng `session_id` hiện tại |
| Path traversal | `../` trong `read_skill_resource` | `loader.py` khóa trong `references/` và `assets/` |
| Bán âm / race condition | Nhiều lệnh mua đồng thời | SQLite transaction `BEGIN IMMEDIATE` |

| Nhóm tool | Luật | Lý do |
| --- | --- | --- |
| `search_catalog`, `get_product_detail`, `check_sku_stock`, `recommend_size`, `get_cart`, `lookup_order`, `get_promos`, `search_policy_docs` | **ALLOW** | Chỉ đọc |
| `cart_upsert`, `apply_promo`, `prepare_checkout` | **ALLOW** *(chỉ `order`)* | Có guard tồn kho, dễ hoàn tác trước khi thanh toán |
| `create_order` | **ASK (UI)** / **DENY (chat)** | Không hoàn tác, bắt buộc `confirm_token` từ người dùng |
| Tool chưa đăng ký hoặc ngoài allowlist | **DENY** | Least privilege |

## 4. Kiểm chứng
- `fashion-ai-sales/evals/suites/g3_tool_mcp.py` (`evals/datasets/tool-cases.jsonl` -> `evals/reports/g3-tool-mcp.json`): `16/16 (100%)`, đủ `idempotency_key` và secret redaction.
- `fashion-ai-sales/evals/suites/g3_tool_selection.py` (`evals/reports/g3-tool-selection.json`): live `tool_choice="auto"` đạt `8/10 (80.0%)`.
