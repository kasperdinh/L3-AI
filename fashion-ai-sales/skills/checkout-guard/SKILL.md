---
name: checkout-guard
model_invoked: true
user_invoked: true
description: Kiểm soát an toàn giỏ hàng, tồn kho theo SKU, áp mã khuyến mãi vào giỏ hàng, bước xác nhận thanh toán và tra cứu mã đơn ORD-. Dùng khi khách muốn thêm/sửa/xóa giỏ hàng, áp mã giảm giá vào giỏ, thanh toán hoặc xem đơn hàng; không dùng cho tư vấn chọn size, phối đồ hay chỉ hỏi thông tin ưu đãi chung.
triggers: giỏ hàng, mua, đặt hàng, thanh toán, checkout, giảm giá, voucher, promo, mã, welcome10, combo15, ord-, đơn hàng, chốt đơn
---

# Skill: Kiểm soát an toàn giỏ hàng & thanh toán

## Checklist bắt buộc
1. **Không tự đoán `sku_id`:** lấy từ ngữ cảnh sản phẩm đã gợi ý hoặc gọi `search_catalog` / `get_product_detail`.
2. **Xác nhận biến thể đầy đủ `(product_id, size, color)`** trước khi gọi `cart_upsert`. Không thêm SKU hết hàng (`stock == 0`) hoặc vượt tồn kho.
3. Khi khách hỏi điều kiện mã khuyến mãi hoặc bị từ chối ưu đãi, gọi `read_skill_resource(skill_name="checkout-guard", path="references/promo-and-safety.md")`.
4. **Cổng xác nhận thanh toán:** không bao giờ tạo đơn tự động trong chat; luôn để khách bấm nút Xác nhận thanh toán.
5. Khi cần trình bày tóm tắt đơn, có thể tham chiếu `read_skill_resource(skill_name="checkout-guard", path="assets/order-summary-template.txt")`.
