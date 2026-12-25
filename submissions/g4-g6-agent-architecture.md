# G4, G5 & G6 — Agent, Multi-Agent & Orchestrator Design

## 1. G4 · Agent (`A01–A08`, `AG 01–AG 09`)

- **Autonomy level (`AG 01`):** **L2 (bounded tool-use agent with HITL gate)**. Dùng agent thay vì workflow cố định vì câu hỏi khách hàng tự do, đa ý định (tìm áo + hỏi size + kiểm chính sách + sửa giỏ) và cần quyết định động tool nào cần gọi. Thao tác không thể hoàn tác (`create_order`) luôn bắt buộc người duyệt.
- **Vòng lặp có nhiều điểm dừng (`A01`, `AG 02`):**
  1. `end_turn` tự nhiên
  2. `max_turns=6` (+ `worker_finalize` với `tools=None`)
  3. `token_budget_per_run=60000`
  4. `wall_clock_limit_seconds=90` (env `AGENT_WALL_CLOCK_SECONDS`)
  5. `NO_PROGRESS_DETECTED` (dừng nếu cùng một lời gọi tool+args lỗi lặp lại ≥2 lần liên tiếp)
  6. `SERVICE_PAUSED` kill switch (`AGENT_KILL_SWITCH=true`) & escalate sang thao tác trực tiếp trên UI
- **Context engineering & memory (`A02`, `A05`, `AG 05`, `AG 08`):**
  - `compact_history_for_budget()` tóm tắt các lượt cũ khi lịch sử vượt ngưỡng ký tự (giữ nguyên 4 lượt gần nhất).
  - `compact_tool_result_for_llm()` bỏ dữ liệu thừa của catalog trước khi đưa lại vào context.
  - Stable system prompt prefix + `cache_control: {"type": "ephemeral"}` trên `AnthropicAdapter`.
  - Trạng thái hội thoại & `product_context` lưu bền vào SQLite (`session_states`) để chạy tiếp sau khi restart backend.
- **Evaluation (`A03`, `AG 07`):**
  - Kiểm tra deterministic trước (`pytest`, `schema_validator`, `evals/run_eval.py --mode offline`), sau đó mới dùng LLM-as-Judge (`--judge`, khung LARF).
  - **`pass@k` vs `pass^k`:** `pass@k` đo xác suất có *ít nhất 1 lần* đúng trong `k` lần thử (hữu ích khi khám phá); `pass^k` đo xác suất *cả k lần đều đúng* (quan trọng cho luồng bán hàng/production nơi sự ổn định mới đáng tin).
- **Failure taxonomy từ trace thật (`A08`):**

| Mã / Trace thật | Loại lỗi | Cách khắc phục & ca eval phòng ngừa |
| --- | --- | --- |
| `tr_cc0bf6d35a` | Agent đoán mò `sku_id` 6 lần liên tiếp | Cấp `product_context` + `NO_PROGRESS_DETECTED` + `checkout-guard` |
| `tr_239df4de63` | Chạm `max_turns` ngay sau `cart_upsert`, text rỗng | `worker_finalize` (`tools=None`) + test `test_worker_finalizes_cleanly_when_max_turns_reached` |
| `tr_a2cd44756b` | `TOKEN_BUDGET_EXCEEDED` do overhead gateway 2.2k/call | Nâng budget + compaction kết quả tool |
| `tr_baafeeb08a` | `{"workers": []}` bị coi là JSON lỗi | Chuẩn hóa `OrchestratorPlan` với `intent` rõ ràng + `test_orchestrator_accepts_empty_worker_plan` |
| `mr-can-tyres-shop` | HTTP 410 `ModelDeprecated` từ upstream proxy | Fail-fast `4xx`, log mã lỗi rõ & kiểm tra upstream |
| `api.nhubcode.io.vn` | Trailing SSE `data: [DONE]` làm hỏng `json.loads` | Gửi `stream: false` + `_parse_json_body()` dùng `raw_decode` |

## 2. G5 · Multi-Agent (`M01–M03`, `AG 13–AG 14`)

- **Topology đã chọn (`AG 13`):** **Supervisor / Orchestrator-Workers có ranh giới cứng** (`orchestrator` → `advisor || policy` song song → `order` tuần tự). Chi phí token ước tính ~1.3x–2.0x so với single-agent trên câu hỏi đa ý định, đổi lại cô lập context, tối ưu tier model (`fast` cho routing/policy/order, `balanced` chỉ cho `advisor`), và giảm rủi ro tool leak giữa các vai trò.
- **Delegation brief (`M02`):** `PlanStep(worker, goal, done_when)` + allowlist tool tối thiểu + `per_worker_budget` + `worker_timeout_seconds` + `AGENT.md` riêng từng worker.
- **Reconciliation (`M03`):** `OrchestratorRuntime` là người tích hợp duy nhất; artifact UI (`product_cards`, `citations`, `cart_summary`, `order`) luôn lấy từ **kết quả tool thật** dưới `artifacts_lock` (không tin text model nếu mâu thuẫn).
- **MCP vs A2A (`AG 14`):** dùng **MCP** để kết nối agent với *tools & resources* (`sales-mcp`); dùng **A2A** khi nhiều *agent độc lập của các hệ thống/team khác nhau* cần giao tiếp tác vụ. Mọi dữ liệu trả về từ worker hoặc tài liệu ngoài đều coi là untrusted input (kiểm tra `indirect_injection_flagged`).

## 3. G6 · Orchestrator (`O01–O03`, `AG 11–AG 12`)

- **Routing vs Orchestrator-Workers (`O01`):** luôn ưu tiên **`heuristic_first_routing`** (deterministic, 0 token, 0ms) cho pattern rõ ràng trước khi gọi LLM planner.
- **Retries, budgets & graceful degradation (`O02`, `AG 11`):**
  - `_post_json()` retry có exponential backoff tối đa 2 lần chỉ cho lỗi tạm thời (`429`, `5xx`, timeout, network); fail-fast cho lỗi vĩnh viễn (`4xx`).
  - Write tool hỗ trợ `idempotency_key` để retry không lặp tác dụng phụ.
  - `ThreadPoolExecutor` giới hạn fan-out theo danh sách worker (tối đa 2 song song: `advisor || policy`), kèm `future.result(timeout=worker_timeout_seconds)`. Nếu 1 worker timeout/lỗi, synthesis vẫn trả kết quả từ worker còn lại và ghi rõ phần lỗi (`WORKER_TIMEOUT`).
- **Evaluator & calibration (`O03`, `AG 12`):** `judge_larf()` trong `evals/run_eval.py` dùng model `balanced` (tách biệt với worker `fast`) để chấm `L/A/R/F`. Ghi chú trung thực: chưa calibrate với 30–50 nhãn chấm tay của người — đây là bước tiếp theo khi mở rộng sang production.
