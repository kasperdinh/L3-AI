# API Contract — Mini AI Sales & Advisory

## 1. Conventions
- Tiền tệ: số nguyên `VND` (ví dụ: `399000` = 399.000đ).
- Mọi response từ `/chat` và `/actions` trả về `trace_id` để truy vết.
- Lỗi nghiệp vụ trả về JSON chuẩn `{ "error": { "code": "...", "message": "..." }, "trace_id": "..." }`.
- Trạng thái phiên checkout: `browse` → `cart` → `review` → `confirm` → `paid`.

## 2. Endpoints

### `POST /api/chat`
Gửi tin nhắn văn bản tự nhiên của người dùng.

**Request**
```json
{
  "session_id": "sess_123",
  "message": "Nam 1m72 68kg cần sơ mi công sở màu sáng ít nhăn dưới 500k"
}
```

**Response**
```json
{
  "session_id": "sess_123",
  "trace_id": "tr_abc123",
  "reply": "Dựa trên số đo 1m72 / 68kg, bạn hợp size L (hoặc M nếu thích gọn hơn)...",
  "state": "browse",
  "citations": [
    { "source": "docs/size-guide.md", "section": "1. Bảng size áo nam (Regular Fit)" }
  ],
  "product_cards": [
    {
      "product_id": "shirt-bamboo-01",
      "name": "Sơ mi Bamboo Công sở Ít Nhăn",
      "category": "shirt",
      "gender": "male",
      "fit": "regular",
      "fabric": "Bamboo pha Cotton",
      "features": ["thoáng khí", "ít nhăn"],
      "price_vnd": 420000,
      "recommended_size": "L",
      "available_colors": ["Trắng", "Xanh nhạt"],
      "skus": [
        { "sku_id": "shirt-bamboo-01-L-WHT", "size": "L", "color": "Trắng", "stock": 12 }
      ],
      "reason": "Đúng tiêu chí công sở, ít nhăn, màu sáng và dưới 500k."
    }
  ],
  "cart_summary": null,
  "ui_actions": [
    {
      "id": "act_size_01",
      "type": "view_size_chart",
      "label": "Xem bảng size",
      "payload": { "product_id": "shirt-bamboo-01" }
    }
  ],
  "order": null
}
```

### `POST /api/actions`
Gửi sự kiện nút bấm có cấu trúc từ giao diện (không phụ thuộc LLM parse text).

**Action types hỗ trợ:**
- `add_to_cart`: `{ "sku_id": "...", "qty": 1 }`
- `update_cart_item`: `{ "sku_id": "...", "qty": 2 }`
- `remove_cart_item`: `{ "sku_id": "..." }`
- `view_size_chart`: `{ "product_id": "..." }`
- `apply_promo`: `{ "code": "WELCOME10" }`
- `proceed_to_checkout`: `{}`
- `confirm_payment`: `{ "confirm_token": "...", "customer_name": "...", "customer_phone": "...", "shipping_address": "..." }`
- `lookup_order`: `{ "order_id": "ORD-..." }`

**Response:** Cùng schema `ChatResponse` ở trên.

### `GET /api/products`
Lọc catalog trực tiếp: `q`, `category`, `gender`, `fit`, `color`, `max_price`, `feature`.

### `GET /api/cart/{session_id}`
Lấy chi tiết giỏ hàng hiện tại của phiên.

### `GET /api/orders/{order_id}`
Tra cứu thông tin đơn hàng theo mã đơn.

### `GET /api/traces/{trace_id}`
Lấy trace kỹ thuật của một lượt xử lý.
