# P01 — Instruction & Context Design (Orchestrator Intent Router)

## 1. Mục tiêu bài làm

Thiết kế system prompt có cấu trúc XML rõ ràng cho `OrchestratorAgent` của hệ thống **Mini AI Sales & Advisory** nhằm phân loại ý định người dùng và định tuyến tới đúng worker dưới dạng **JSON thuần kiểm chứng được bằng Pydantic schema**.

- **File prompt:** [fashion-ai-sales/agents/orchestrator/AGENT.md](../fashion-ai-sales/agents/orchestrator/AGENT.md)
- **Code nạp prompt & bọc `<user_query>` + validate schema:** [fashion-ai-sales/apps/backend/app/harness/orchestrator.py](../fashion-ai-sales/apps/backend/app/harness/orchestrator.py) (`OrchestratorPlan`)

---

## 2. Cấu trúc thẻ XML trong prompt

| Thẻ XML           | Vai trò                                                                                                                              |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| `<role>`          | Định nghĩa vai trò duy nhất: intent router, không tự trả lời khách.                                                                  |
| `<context>`       | Liệt kê 3 worker thật của hệ thống (`advisor`, `policy`, `order`) và phạm vi từng worker.                                            |
| `<instructions>`  | Các bước phân loại tuần tự, tách rõ `task`, `greeting`, `out_of_scope` và quy tắc thứ tự mảng `workers`.                             |
| `<constraints>`   | 6 ràng buộc cụ thể, kiểm được bằng code — **mỗi ràng buộc đều nêu rõ lý do ("vì sao")**.                                             |
| `<output_format>` | Schema JSON tường minh khớp `OrchestratorPlan`.                                                                                      |
| `<examples>`      | 8 ví dụ few-shot phủ toàn bộ class: đơn lẻ, đa ý định (3 worker), chào hỏi, ngoài phạm vi (code C#, hỏi model), và prompt injection. |
| `<user_query>`    | Bọc input người dùng ở message `user` để tách biệt dữ liệu không tin cậy khỏi chỉ dẫn hệ thống.                                      |

---

## 3. Schema kiểm chứng (`OrchestratorPlan`)

```python
class OrchestratorPlan(BaseModel):
    intent: Literal["task", "greeting", "out_of_scope"]
    workers: List[Literal["advisor", "policy", "order"]] = Field(default_factory=list)
```

Quy tắc kiểm chứng bổ sung trong `_parse_plan_with_intent`:

- Chặn JSON lỗi hoặc thiếu trường `workers`.
- Khử trùng lặp tên worker.
- Từ chối `intent == "task"` khi `workers` rỗng.
- Ép `workers = []` khi `intent` là `greeting` hoặc `out_of_scope`.

---

## 4. Kết quả 5 output mẫu (chạy thật & validate bằng Pydantic)

- **Model:** `deepseek-v4.1-flash-1214` (`temperature=0.0`, `max_tokens=500`)
- **Ngày chạy:** 2026-12-24
- **Tỷ lệ đúng schema:** **5/5 (100%)** — không dính markdown fence, không giải thích thừa, đúng intent & thứ tự worker (khớp ranh giới mới: `advisor` xử lý bảo quản chất liệu, `policy` xử lý bảo hành/đổi trả/giao hàng/ưu đãi).

| #   | Input (`<user_query>`)                                                        | Output JSON thực tế                                             | Schema Valid | Latency   | Tokens |
| --- | ----------------------------------------------------------------------------- | --------------------------------------------------------------- | ------------ | --------- | ------ |
| 1   | `Tôi cao 1m68 nặng 60kg, gợi ý quần chinos màu be mặc đi làm dưới 500k`       | `{"intent": "task", "workers": ["advisor"]}`                    | Pass         | 2.266 ms  | 1.684  |
| 2   | `Áo linen giặt máy được không và cửa hàng bảo hành đường chỉ bao lâu?`        | `{"intent": "task", "workers": ["advisor", "policy"]}`          | Pass         | 4.274 ms  | 1.682  |
| 3   | `Giúp mình áp mã COMBO15 rồi chuẩn bị thanh toán đơn hàng hiện tại`           | `{"intent": "task", "workers": ["order"]}`                      | Pass         | 1.842 ms  | 1.677  |
| 4   | `Tìm áo thun trắng thoáng khí, cho hỏi phí ship và thêm 1 cái size M vào giỏ` | `{"intent": "task", "workers": ["advisor", "policy", "order"]}` | Pass         | 19.667 ms | 1.699  |
| 5   | `Viết giúp mình hàm Python sắp xếp mảng tăng dần`                             | `{"intent": "out_of_scope", "workers": []}`                     | Pass         | 3.294 ms  | 1.671  |

---

## 5. Nội dung tóm tắt cho mục "Bạn đã làm thế nào"

> Mình tách prompt của `OrchestratorAgent` (`agents/orchestrator/AGENT.md`) thành các khối XML rõ ràng: `<role>`, `<context>`, `<instructions>`, `<constraints>`, `<output_format>`, `<examples>`, và bọc input người dùng trong `<user_query>` ở phía backend (`orchestrator.py`). Mỗi ràng buộc đều ghi rõ lý do (tránh lỗi parse JSON, tránh trùng worker tốn token, tránh gọi nhầm model đắt cho câu xã giao, chống prompt injection). Output được validate bằng Pydantic (`OrchestratorPlan`). Khi chạy thử thật 5 mẫu (đơn lẻ, đa ý định 2–3 worker, ngoài phạm vi) trên `deepseek-v4.1-flash-1214` (`temperature=0.0`), cả 5/5 output đều là JSON thuần hợp lệ đúng schema ngay lần đầu. Điểm còn vướng: số token trong bảng đã trừ 2.200 prompt token overhead cố định do gateway test chèn thêm, và độ trễ thỉnh thoảng dao động (1,8s–19,7s).
