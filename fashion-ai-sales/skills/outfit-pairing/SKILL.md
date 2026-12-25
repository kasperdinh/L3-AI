---
name: outfit-pairing
model_invoked: true
user_invoked: true
owner: BaoDN7
version: "1.1.0"
status: active
deprecated_at: null
changelog: "1.0.0: quy trình phối đồ 3-tier; 1.1.0: thêm bounded loop nới bộ lọc, ghi chú script N/A và release metadata"
description: Gợi ý phối đồ hoàn chỉnh theo hoàn cảnh (công sở, đi chơi, du lịch, mùa nóng, trời se lạnh) và nguyên tắc phối màu. Dùng khi khách hỏi mặc gì/phối set đồ; không dùng khi khách chỉ kiểm tra giỏ hàng hoặc mã đơn.
triggers: phối đồ, mặc kèm, set đồ, outfit, đi làm, công sở, đi chơi, du lịch, dự tiệc, mùa hè, se lạnh, layering, kết hợp
---

# Skill: Gợi ý phối đồ theo hoàn cảnh

## Quy trình mặc định (Default workflow)
1. Xác định hoàn cảnh sử dụng và tone màu mong muốn của khách.
2. Gọi `search_catalog` cho **từng món** trong set đồ (vd: 1 áo + 1 quần, hoặc thêm áo khoác/blazer).
3. Nếu cần ma trận phối màu và chọn chất liệu theo mùa, gọi `read_skill_resource(skill_name="outfit-pairing", path="references/color-and-occasion.md")`.
4. Giải thích ngắn gọn lý do form dáng & chất liệu từng món hợp hoàn cảnh.
5. Nhắc nhẹ khách về mốc freeship **500.000đ** hoặc mã `COMBO15` cho đơn từ **800.000đ** khi mua theo set.

## Vòng lặp phản hồi có giới hạn (Bounded feedback loops)
- **Bộ lọc quá chặt trả về 0 sản phẩm (tối đa 1 vòng):** nới nhẹ 1 tiêu chí phụ (màu tương đồng hoặc chất liệu gần nhất), nêu rõ điểm khác biệt; không lặp lại truy vấn trùng.
- **Thiếu một món trong set (tối đa 1 vòng):** gợi ý món thay thế còn hàng cùng tone màu; nếu không còn, báo rõ và đề xuất món còn sẵn.

## Scripts & Quyền hạn
- Skill này hiện **không sử dụng script** (`scripts/`: none) — toàn bộ truy xuất đi qua tool read-only `search_catalog` và `read_skill_resource` (degree of freedom: **medium** — linh hoạt trong phạm vi dữ liệu thật từ catalog).

## Changelog
- `1.1.0`: thêm bounded feedback loop, ghi chú permission/degree of freedom, `owner`, `version` (S05/S06/S07).
- `1.0.0`: phát hành bản 3-tier kèm `references/color-and-occasion.md`.
