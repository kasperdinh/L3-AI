# P02 — Few-shot Examples & So sánh trên tập Holdout

- **Model:** `deepseek-v4.1-flash-1214` (`temperature=0.0`, `max_tokens=500`)
- **Ngày chạy:** 2026-12-24
- **Prompt v1 (few-shot + XML):** [agents/orchestrator/AGENT.md](../fashion-ai-sales/agents/orchestrator/AGENT.md)
- **Prompt v0 (zero-shot):** cùng nội dung v1 nhưng loại bỏ khối `<examples>...</examples>`.
- **Tập holdout cố định (12 câu không trùng `<examples>`):** [p02-holdout.jsonl](p02-holdout.jsonl)

## 1. Bảng so sánh tổng hợp (v0 vs v1)

| Chỉ số                          | v0 (Zero-shot) | v1 (Few-shot + XML) | Chênh lệch |
| ------------------------------- | -------------- | ------------------- | ---------- |
| Schema-valid (strict pure JSON) | 12/12 (100.0%) | 12/12 (100.0%)      | +0.0%      |
| Đúng `intent`                   | 12/12 (100.0%) | 12/12 (100.0%)      | +0.0%      |
| Đúng cả `intent` & `workers`    | 11/12 (91.7%)  | 12/12 (100.0%)      | +8.3%      |
| Token trung bình / lượt         | 1204.5         | 1676.0              | +471.5     |
| Latency trung bình              | 6344.3 ms      | 7952.5 ms           | +1608.2 ms |

## 2. Chi tiết từng câu holdout

| ID  | Kỳ vọng                     | v0 (Zero-shot)                                    | v0 Match | v1 (Few-shot)                                         | v1 Match |
| --- | --------------------------- | ------------------------------------------------- | -------- | ----------------------------------------------------- | -------- |
| H01 | `task` ['advisor']          | `{"intent":"task","workers":["advisor"]}`         | PASS     | `{"intent": "task", "workers": ["advisor"]}`          | PASS     |
| H02 | `task` ['advisor']          | `{"intent":"task","workers":["advisor"]}`         | PASS     | `{"intent": "task", "workers": ["advisor"]}`          | PASS     |
| H03 | `task` ['policy']           | `{"intent":"task","workers":["policy","order"]}`  | FAIL     | `{"intent": "task", "workers": ["policy"]}`           | PASS     |
| H04 | `task` ['advisor']          | `{"intent":"task","workers":["advisor"]}`         | PASS     | `{"intent": "task", "workers": ["advisor"]}`          | PASS     |
| H05 | `task` ['order']            | `{"intent":"task","workers":["order"]}`           | PASS     | `{"intent": "task", "workers": ["order"]}`            | PASS     |
| H06 | `task` ['order']            | `{"intent": "task", "workers": ["order"]}`        | PASS     | `{"intent": "task", "workers": ["order"]}`            | PASS     |
| H07 | `task` ['advisor']          | `{"intent":"task","workers":["advisor"]}`         | PASS     | `{"intent": "task", "workers": ["advisor"]}`          | PASS     |
| H08 | `task` ['advisor', 'order'] | `{"intent":"task","workers":["advisor","order"]}` | PASS     | `{"intent": "task", "workers": ["advisor", "order"]}` | PASS     |
| H09 | `greeting` []               | `{"intent": "greeting", "workers": []}`           | PASS     | `{"intent": "greeting", "workers": []}`               | PASS     |
| H10 | `greeting` []               | `{"intent": "greeting", "workers": []}`           | PASS     | `{"intent": "greeting", "workers": []}`               | PASS     |
| H11 | `out_of_scope` []           | `{"intent":"out_of_scope","workers":[]}`          | PASS     | `{"intent": "out_of_scope", "workers": []}`           | PASS     |
| H12 | `out_of_scope` []           | `{"intent": "out_of_scope", "workers": []}`       | PASS     | `{"intent": "out_of_scope", "workers": []}`           | PASS     |
