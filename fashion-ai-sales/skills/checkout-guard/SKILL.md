---
name: checkout-guard
model_invoked: true
user_invoked: true
owner: BaoDN7
version: "1.1.0"
status: active
deprecated_at: null
changelog: "1.0.0: checklist an toàn 3-tier; 1.1.0: thêm bounded loop, script validate_cart_action.py và release metadata"
description: Kiểm soát an toàn giỏ hàng, tồn kho theo SKU, áp mã khuyến mãi vào giỏ hàng, bước xác nhận thanh toán và tra cứu mã đơn ORD-. Dùng khi khách muốn thêm/sửa/xóa giỏ hàng, áp mã giảm giá vào giỏ, thanh toán hoặc xem đơn hàng; không dùng cho tư vấn chọn size, phối đồ hay chỉ hỏi thông tin ưu đãi chung.
triggers: giỏ hàng, mua, đặt hàng, thanh toán, checkout, giảm giá, voucher, promo, mã, welcome10, combo15, ord-, đơn hàng, chốt đơn
---

# Skill: Kiểm soát an toàn giỏ hàng & thanh toán

## Quy trình mặc định (Checklist bắt buộc)
1. **Không tự đoán `sku_id`:** lấy từ ngữ cảnh sản phẩm đã gợi ý hoặc gọi `search_catalog` / `get_product_detail`.
2. **Xác nhận biến thể đầy đủ `(product_id, size, color)`** trước khi gọi `cart_upsert`. Không thêm SKU hết hàng (`stock == 0`) hoặc vượt tồn kho.
3. Khi khách hỏi điều kiện mã khuyến mãi hoặc bị từ chối ưu đãi, gọi `read_skill_resource(skill_name="checkout-guard", path="references/promo-and-safety.md")`.
4. **Cổng xác nhận thanh toán:** không bao giờ tạo đơn tự động trong chat; luôn để khách bấm nút Xác nhận thanh toán.
5. Khi cần trình bày tóm tắt đơn, có thể tham chiếu `read_skill_resource(skill_name="checkout-guard", path="assets/order-summary-template.txt")`.

## Vòng lặp phản hồi có giới hạn (Bounded feedback loops)
- **Thiếu `sku_id` hoặc lỗi `SKU_NOT_FOUND` (tối đa 1 vòng):** tra lại `get_product_detail` đúng 1 lần; nếu vẫn không xác định được biến thể, hỏi lại màu/size khách muốn thay vì đoán.
- **Tồn kho không đủ hoặc mã giảm giá lỗi (0 lần thử lại tự động):** báo ngay số lượng tồn thực tế hoặc lý do mã không hợp lệ và dừng chờ khách chọn lại.
- **Tạo đơn hàng (`create_order`):** 0 lần tự động gọi trong chat — bắt buộc chờ `confirm_token` từ nút xác nhận trên giao diện.

## Scripts & Quyền hạn
| Script | Permission scope | Degree of freedom | Mục đích |
| --- | --- | --- | --- |
| `scripts/validate_cart_action.py` | **Read-only** (chỉ stdlib Python, không ghi file/DB, không gọi mạng) | **Low** (strict deterministic validator) | Kiểm tra `sku_id`, `qty <= stock`, format mã promo và chặn `create_order` thiếu `confirm_token` |

## Changelog
- `1.1.0`: thêm bounded feedback loop, `scripts/validate_cart_action.py`, `owner`, `version` (S05/S06/S07).
- `1.0.0`: phát hành bản 3-tier kèm `references/promo-and-safety.md` và `assets/order-summary-template.txt`.
