---
name: outfit-pairing
model_invoked: true
user_invoked: true
description: Gợi ý phối đồ hoàn chỉnh theo hoàn cảnh (công sở, đi chơi, du lịch, mùa nóng, trời se lạnh) và nguyên tắc phối màu. Dùng khi khách hỏi mặc gì/phối set đồ; không dùng khi khách chỉ kiểm tra giỏ hàng hoặc mã đơn.
triggers: phối đồ, mặc kèm, set đồ, outfit, đi làm, công sở, đi chơi, du lịch, dự tiệc, mùa hè, se lạnh, layering, kết hợp
---

# Skill: Gợi ý phối đồ theo hoàn cảnh

## Quy trình
1. Xác định hoàn cảnh sử dụng và tone màu mong muốn của khách.
2. Gọi `search_catalog` cho **từng món** trong set đồ (vd: 1 áo + 1 quần, hoặc thêm áo khoác/blazer).
3. Nếu cần ma trận phối màu và chọn chất liệu theo mùa, gọi `read_skill_resource(skill_name="outfit-pairing", path="references/color-and-occasion.md")`.
4. Giải thích ngắn gọn lý do form dáng & chất liệu từng món hợp hoàn cảnh.
5. Nhắc nhẹ khách về mốc freeship **500.000đ** hoặc mã `COMBO15` cho đơn từ **800.000đ** khi mua theo set.
