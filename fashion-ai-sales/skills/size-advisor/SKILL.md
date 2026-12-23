---
name: size-advisor
model_invoked: true
user_invoked: true
description: Tư vấn chọn size quần áo theo chiều cao, cân nặng, số đo vòng ngực/eo/mông và form dáng (slim, regular, oversize). Dùng khi khách hỏi cỡ/size hoặc phân vân giữa 2 size; không dùng cho câu hỏi chính sách đổi trả/giao hàng.
triggers: size, cỡ, chiều cao, cân nặng, kg, cm, 1m, ngực, eo, mông, chật, rộng, slim, oversize, mặc vừa
---

# Skill: Tư vấn chọn size chính xác

## Quy trình
1. Kiểm tra dữ liệu đã có: `category`/`product_id`, `gender`, `fit`, `height_cm`, `weight_kg`, `chest_cm`, `waist_cm`, `hip_cm`.
2. Nếu thiếu **cả** cặp `(height_cm, weight_kg)` **và** số đo chính (`chest_cm` cho áo; `waist_cm`/`hip_cm` cho quần) → dừng suy đoán và hỏi lại đúng trường còn thiếu.
3. Gọi tool `recommend_size` để lấy kết quả định lượng và bảng size tham chiếu.
4. Nếu số đo sát biên giữa 2 size hoặc form `slim`/`oversize` cần xử lý tinh tế, gọi `read_skill_resource(skill_name="size-advisor", path="references/fit-and-edge-cases.md")`.
5. Kiểm tra tồn kho của size đề xuất trên các màu đang còn hàng trước khi kết luận.
