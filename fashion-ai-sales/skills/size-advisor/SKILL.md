---
name: size-advisor
model_invoked: true
user_invoked: true
owner: BaoDN7
version: "1.1.0"
status: active
deprecated_at: null
changelog: "1.0.0: quy trình chọn size 3-tier; 1.1.0: thêm bounded loop, script validate_measurements.py và release metadata"
description: Tư vấn chọn size quần áo theo chiều cao, cân nặng, số đo vòng ngực/eo/mông và form dáng (slim, regular, oversize). Dùng khi khách hỏi cỡ/size hoặc phân vân giữa 2 size; không dùng cho câu hỏi chính sách đổi trả/giao hàng.
triggers: size, cỡ, chiều cao, cân nặng, kg, cm, 1m, ngực, eo, mông, chật, rộng, slim, oversize, mặc vừa
---

# Skill: Tư vấn chọn size chính xác

## Quy trình mặc định (Default workflow)
1. Kiểm tra dữ liệu đã có: `category`/`product_id`, `gender`, `fit`, `height_cm`, `weight_kg`, `chest_cm`, `waist_cm`, `hip_cm`.
2. Nếu thiếu **cả** cặp `(height_cm, weight_kg)` **và** số đo chính (`chest_cm` cho áo; `waist_cm`/`hip_cm` cho quần) → dừng suy đoán và hỏi lại đúng trường còn thiếu.
3. Gọi tool `recommend_size` để lấy kết quả định lượng và bảng size tham chiếu.
4. Nếu số đo sát biên giữa 2 size hoặc form `slim`/`oversize` cần xử lý tinh tế, gọi `read_skill_resource(skill_name="size-advisor", path="references/fit-and-edge-cases.md")`.
5. Kiểm tra tồn kho của size đề xuất trên các màu đang còn hàng trước khi kết luận.

## Vòng lặp phản hồi có giới hạn (Bounded feedback loops)
- **Thiếu / sai khoảng số đo (tối đa 1 vòng):** hỏi lại đúng thông số thiếu hoặc bất thường (vd: `height_cm` ngoài `120–220`, `weight_kg` ngoài `30–180`); không tự bịa số đo.
- **Hết hàng ở size đề xuất (tối đa 1 vòng):** kiểm tra màu khác cùng size hoặc mẫu tương đương còn hàng; nếu vẫn không có, báo rõ hết hàng và dừng.

## Scripts & Quyền hạn
| Script | Permission scope | Degree of freedom | Mục đích |
| --- | --- | --- | --- |
| `scripts/validate_measurements.py` | **Read-only** (chỉ stdlib Python, không ghi file/DB, không gọi mạng) | **Low** (deterministic JSON validator) | Kiểm tra đủ trường và khoảng hợp lệ của số đo trước khi gọi `recommend_size` |

## Changelog
- `1.1.0`: thêm bounded feedback loop, `scripts/validate_measurements.py`, `owner`, `version` (S05/S06/S07).
- `1.0.0`: phát hành bản 3-tier kèm `references/fit-and-edge-cases.md`.
