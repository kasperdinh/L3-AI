# G3 — Tool Calling & MCP Architecture + Threat Model (`T01–T03`)

## 1. Host / Client / Server & Primitives (`T02`)

- **Host:** Ứng dụng **Mini AI Sales & Advisory** (`apps/backend/app/harness/orchestrator.py`).
- **Client:** `SalesMCPClient` (`apps/backend/app/harness/mcp_client.py`) nói JSON-RPC 2.0 qua stdio (có chế độ in-process cho unit test).
- **Server:** `fashion-ai-sales/mcp_server/server.py` (`sales-mcp`, khai báo tại `fashion-ai-sales/.mcp.json`, không hardcode secret).

| Primitive | Mục đích | Trong `sales-mcp` |
| --- | --- | --- |
| **Tools** | Hành động có thể đọc/ghi dữ liệu, do model gọi | 11 tools (`7` read, `4` write có `idempotency_key`) |
| **Resources** | Dữ liệu chỉ đọc theo URI do client/host cấp | `sales://promos`, `sales://size-guide` |
| **Prompts** | Mẫu chỉ dẫn tái sử dụng do server cung cấp | Hiện quản lý tập trung tại `agents/*/AGENT.md` (chưa expose qua MCP) |

- **Transport: `stdio` vs Streamable HTTP**
  - Chọn **`stdio`** cho project local: không mở port mạng, tiến trình con kế thừa đúng môi trường local, dễ test qua MCP Inspector (`npx @modelcontextprotocol/inspector`).
  - Dùng **Streamable HTTP** khi: nhiều client dùng chung 1 MCP server từ xa, cần scale ngang, OAuth/SSO, hoặc server chạy ở container riêng.

## 2. Quy chuẩn Tool Schema & Error Handling (`T01`, `AG 03`, `AG 04`, `PE 11`)

- Mỗi tool có `name`, `description` rõ, `inputSchema` JSON Schema chặt (`required`, `type`, `enum`, `minimum`), kiểm tra bằng `validate_tool_arguments()` trước khi thực thi.
- Kết quả `tool_result` trả về đúng `tool_call_id` ở lượt kế tiếp, gộp các tool song song trong cùng lượt (`AnthropicAdapter` merge consecutive `tool_result` blocks).
- Lỗi tool trả `is_error=True` kèm `code` + `message` có thể sửa được (vd: `SCHEMA_VALIDATION_ERROR`, `SKU_NOT_FOUND`, `CONFIRM_REQUIRED`).
- Toàn bộ 4 write tool (`cart_upsert`, `apply_promo`, `prepare_checkout`, `create_order`) khai báo `idempotency_key` để chống lặp tác dụng phụ khi retry.
- Output `search_catalog` / `get_product_detail` được rút gọn qua `compact_tool_result_for_llm()` kèm mã dễ đọc (`product_id`, `sku_id`).
- `tool_choice` mặc định `auto` (không ép forced tool choice trên các model Claude 5.5 vốn từ chối forced tool choice cùng strict tool use).

## 3. Threat Model & Ma trận quyền Allow / Ask / Deny (`T03`)

| Rủi ro | Bề mặt tấn công | Biện pháp cưỡng chế bằng code |
| --- | --- | --- |
| Tự tạo đơn hàng không phép | Prompt injection ép gọi `create_order` | `PermissionGate`: **DENY** (`CONFIRM_REQUIRED`) khi thiếu `confirm_token` từ UI |
| Gọi tool vượt vai trò | Worker tư vấn cố gọi tool ghi giỏ hàng | `PermissionGate`: **DENY** (`TOOL_NOT_ALLOWED`) theo allowlist từng agent |
| Lộ API key / Bearer token vào trace | Exception/tool trả chuỗi chứa `sk-...` | `redact_secrets()` (`hooks.py`) quét & che mọi trace event trước khi emit/lưu DB |
| Giả mạo `session_id` | Model truyền `session_id` phiên khác | `HookRunner.validate_pre_tool()` ghi đè bắt buộc bằng `session_id` hiện tại |
| Path traversal khi đọc resource | `../` trong `read_skill_resource` | `loader.py` khóa cứng trong `references/` & `assets/` |
| Bán âm / race condition | Nhiều lệnh thêm/mua cùng lúc | SQLite transaction `BEGIN IMMEDIATE` trong `repository.py` |

| Nhóm thao tác | Luật | Lý do |
| --- | --- | --- |
| `search_catalog`, `get_product_detail`, `check_sku_stock`, `recommend_size`, `get_cart`, `lookup_order`, `get_promos`, `search_policy_docs` | **ALLOW** | Chỉ đọc, không gây tác dụng phụ |
| `cart_upsert`, `apply_promo`, `prepare_checkout` | **ALLOW** *(trong allowlist của `order`, có schema + stock guard)* | Dễ hoàn tác trong giỏ hàng trước khi thanh toán |
| `create_order` | **ASK (HITL)** trong UI / **DENY** trong chat | Hành động không thể hoàn tác, bắt buộc có `confirm_token` do người dùng bấm |
| Tool chưa đăng ký hoặc ngoài allowlist | **DENY** | Least privilege |

## 4. Kiểm chứng
- Chạy `evals/tool_eval.py` (16 ca `evals/tool-tasks.jsonl` → `evals/tool-eval-results.json`): kiểm schema, permission denials, `idempotency_key` trên toàn bộ write tools và `redact_secrets()`.
