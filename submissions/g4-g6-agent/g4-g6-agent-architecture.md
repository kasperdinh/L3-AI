# G4, G5 & G6: Agent, Multi-Agent & Orchestrator Design

## 1. G4: Agent (`A01–A08`, `AG 01–AG 09`)
- **Autonomy (`AG 01`):** L2 (bounded tool-use agent có cổng HITL). Chọn agent vì khách hỏi tự do, đa ý định (sản phẩm, size, chính sách, giỏ hàng). Thao tác không hoàn tác (`create_order`) bắt buộc người duyệt.
- **Điểm dừng vòng lặp (`A01`, `AG 02`):**
  1. `end_turn` tự nhiên.
  2. `max_turns=6` (chốt bằng `worker_finalize` với `tools=None`).
  3. `token_budget_per_run=60000`.
  4. `wall_clock_limit_seconds=90` (`AGENT_WALL_CLOCK_SECONDS`).
  5. `NO_PROGRESS_DETECTED` (dừng khi cùng một tool+args lỗi lặp >= 2 lần).
  6. `SERVICE_PAUSED` kill switch (`AGENT_KILL_SWITCH=true`).
- **Context & memory (`A02`, `A05`, `AG 05`, `AG 08`):**
  - `compact_history_for_budget()` giữ 4 lượt gần nhất; `auto_compact_messages()` (`max_chars=12000`) nén ngữ cảnh cũ mà không tách cặp `assistant(tool_calls)` và `tool`.
  - `compact_tool_result_for_llm()` rút gọn payload catalog.
  - Stable prompt prefix kèm `cache_control: {"type": "ephemeral"}` trên `AnthropicAdapter`.
  - Lưu bền `session_states` và `user_memories` (có `source` và `updated_at`) trong SQLite.
- **Evaluation (`A03`, `AG 07`):**
  - Deterministic trước (`pytest`, `schema_validator`, `evals/suites/g4_agent_e2e.py --mode offline`), LLM-as-Judge sau (`--judge`, khung LARF).
  - `pass@k` đo xác suất có ít nhất 1 lần đúng trong `k` lần thử; `pass^k` đo xác suất cả `k` lần đều đúng (trọng tâm production). Kết quả live `k=3` tại `evals/reports/g4-multi-trial.json`: `pass@3=100%`, `pass^3=100%`.
- **Failure taxonomy từ trace thật (`A08`):**

| Mã / Trace | Lỗi | Cách sửa & kiểm thử |
| --- | --- | --- |
| `tr_cc0bf6d35a` | Đoán mò `sku_id` 6 lần liên tiếp | Cấp `product_context`, `NO_PROGRESS_DETECTED`, `checkout-guard` |
| `tr_239df4de63` | Chạm `max_turns` sau `cart_upsert`, text rỗng | `worker_finalize` (`tools=None`) + test `test_worker_finalizes_cleanly_when_max_turns_reached` |
| `tr_a2cd44756b` | `TOKEN_BUDGET_EXCEEDED` do overhead 2.2k/call | Nâng budget + nén tool payload |
| `tr_baafeeb08a` | `{"workers": []}` bị coi là JSON lỗi | Schema `OrchestratorPlan` + `test_orchestrator_accepts_empty_worker_plan` |
| `mr-can-tyres-shop` | HTTP 410 `ModelDeprecated` | Fail-fast `4xx`, log rõ mã lỗi |
| `api.nhubcode.io.vn` | Trailing SSE `data: [DONE]` làm hỏng JSON | Gửi `stream: false` + `_parse_json_body()` dùng `raw_decode` |

## 2. G5: Multi-Agent (`M01–M03`, `AG 13–AG 14`)
- **Topology (`AG 13`):** Supervisor / Orchestrator-Workers có ranh giới cứng (`orchestrator` -> `advisor || policy` -> `order`). Đo bằng `evals/suites/g5_multi_vs_single.py`: tiết kiệm `46.1%` prompt token trung bình, `routing_accuracy=100%`, cô lập quyền ghi cho `order`.
- **Delegation brief (`M02`):** `PlanStep(worker, goal, done_when)`, allowlist tối thiểu, `per_worker_budget`, `worker_timeout_seconds`, `AGENT.md` riêng.
- **Reconciliation (`M03`):** `OrchestratorRuntime` tích hợp duy nhất qua `cross_check_and_merge()`; artifact UI (`product_cards`, `citations`, `cart_summary`, `order`) lấy từ kết quả tool thật dưới `artifacts_lock`.
- **MCP vs A2A (`AG 14`):** dùng MCP nối agent với tools/resources (`sales-mcp`); dùng A2A khi nhiều agent độc lập giao tiếp. Kết quả từ worker hoặc tài liệu ngoài đều được coi là untrusted input và quét `indirect_injection_flagged`.

## 3. G6: Orchestrator (`O01–O03`, `AG 11–AG 12`)
- **Routing (`O01`):** ưu tiên `heuristic_first_routing` (0 token, 0ms) cho pattern rõ ràng trước khi gọi LLM planner.
- **Retries, budgets & degradation (`O02`, `AG 11`):**
  - `_post_json()` retry tối đa 2 lần có backoff chỉ cho lỗi tạm thời (`429`, `5xx`, timeout, network); fail-fast với `4xx`.
  - Write tool dùng `idempotency_key`.
  - `ThreadPoolExecutor` chạy song song tối đa 2 nhánh (`advisor || policy`), kèm `worker_timeout_seconds=45`; một nhánh lỗi vẫn trả kết quả nhánh còn lại kèm mã lỗi.
- **Evaluator & calibration (`O03`, `AG 12`):** `evals/suites/g6_evaluator_loop.py` cải thiện draft `3/6 -> 6/6`. Đã calibrate rubric trên `35` nhãn người chấm trong `evals/datasets/evaluator-calibration.jsonl` (`evals/suites/g6_calibrate_evaluator.py` -> `evals/reports/g6-evaluator-calibration.json`): agreement `68.6% -> 91.4%`, F1 `81.4% -> 93.9%`, Cohen's κ `0.0000 -> 0.7961`.
