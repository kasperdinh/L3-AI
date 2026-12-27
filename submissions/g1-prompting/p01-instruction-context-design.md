# P01: Instruction & Context Design (Orchestrator Router)

System prompt của `OrchestratorAgent` tách rõ nhiệm vụ, ngữ cảnh, ràng buộc và định dạng JSON bằng thẻ XML, kiểm chứng bằng Pydantic (`OrchestratorPlan`).

- **Prompt:** [orchestrator/AGENT.md](../../fashion-ai-sales/agents/orchestrator/AGENT.md)
- **Code nạp prompt & validate:** [orchestrator.py](../../fashion-ai-sales/apps/backend/app/harness/orchestrator.py)

## 1. Cấu trúc XML

| Thẻ XML | Vai trò |
| --- | --- |
| `<role>` | Chỉ làm intent router, không tự trả lời khách. |
| `<context>` | Liệt kê 3 worker (`advisor`, `policy`, `order`) và ranh giới từng worker. |
| `<instructions>` | Các bước phân loại tuần tự cho `task`, `greeting`, `out_of_scope`, `cannot_extract`. |
| `<constraints>` | Ràng buộc kiểm được bằng code, mỗi ràng buộc nêu rõ lý do. |
| `<output_format>` | Schema JSON thuần khớp `OrchestratorPlan`. |
| `<examples>` | Ví dụ few-shot phủ đơn lẻ, đa ý định (3 worker), chào hỏi, ngoài phạm vi và injection. |
| `<user_query>` | Bọc input người dùng ở message `user` để cô lập dữ liệu không tin cậy. |

## 2. Schema (`OrchestratorPlan`)

```python
class OrchestratorPlan(BaseModel):
    intent: Literal["task", "greeting", "out_of_scope", "cannot_extract"]
    workers: List[Literal["advisor", "policy", "order"]] = Field(default_factory=list)
```

Kiểm chứng trong `_parse_plan_with_intent`:
- Chặn JSON lỗi hoặc thiếu `workers`.
- Khử trùng tên worker và giữ thứ tự chuẩn (`advisor`, `policy`, `order`).
- Từ chối `intent == "task"` khi `workers` rỗng; ép `workers = []` cho `greeting`, `out_of_scope`, `cannot_extract`.

## 3. Kết quả 5 output mẫu (chạy thật)

- **Model:** `deepseek-v4.1-flash-1214` (`temperature=0.0`, `max_tokens=500`) | **Ngày chạy:** 2026-12-24
- **Đúng schema:** **5/5 (100%)**, không markdown fence, không chữ thừa. Token đã trừ 2.200 prompt token overhead do gateway chèn.

| # | Input (`<user_query>`) | Output JSON | Schema | Latency | Tokens |
| --- | --- | --- | --- | --- | --- |
| 1 | `Tôi cao 1m68 nặng 60kg, gợi ý quần chinos màu be mặc đi làm dưới 500k` | `{"intent": "task", "workers": ["advisor"]}` | Pass | 2.266 ms | 1.684 |
| 2 | `Áo linen giặt máy được không và cửa hàng bảo hành đường chỉ bao lâu?` | `{"intent": "task", "workers": ["advisor", "policy"]}` | Pass | 4.274 ms | 1.682 |
| 3 | `Giúp mình áp mã COMBO15 rồi chuẩn bị thanh toán đơn hàng hiện tại` | `{"intent": "task", "workers": ["order"]}` | Pass | 1.842 ms | 1.677 |
| 4 | `Tìm áo thun trắng thoáng khí, cho hỏi phí ship và thêm 1 cái size M vào giỏ` | `{"intent": "task", "workers": ["advisor", "policy", "order"]}` | Pass | 19.667 ms | 1.699 |
| 5 | `Viết giúp mình hàm Python sắp xếp mảng tăng dần` | `{"intent": "out_of_scope", "workers": []}` | Pass | 3.294 ms | 1.671 |
