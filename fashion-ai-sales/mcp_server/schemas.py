from __future__ import annotations

from typing import Any, Dict, List

MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "search_catalog",
        "description": "Tìm kiếm sản phẩm quần áo trong catalog SQLite theo loại, giới tính, form, màu, tính năng và ngân sách.",
        "permission": "read",
        "inputSchema": {
            "type": "object",
            "properties": {
                "q": {"type": "string", "description": "Từ khóa tự do"},
                "category": {
                    "type": "string",
                    "enum": ["shirt", "tshirt", "polo", "trousers", "jeans", "jacket", "blazer", "shorts"],
                },
                "gender": {"type": "string", "enum": ["male", "female", "unisex"]},
                "fit": {"type": "string", "enum": ["slim", "regular", "oversize"]},
                "color": {"type": "string", "description": "Màu tiếng Việt, vd: Trắng, Đen, Xanh navy, Be"},
                "feature": {"type": "string", "description": "Tính năng/chất liệu, vd: ít nhăn, thoáng khí, co giãn, linen, bamboo"},
                "max_price_vnd": {"type": "integer", "description": "Ngân sách tối đa (VND)"},
                "limit": {"type": "integer", "default": 4},
            },
        },
    },
    {
        "name": "get_product_detail",
        "description": "Lấy chi tiết sản phẩm, mô tả, lưu ý bảo quản và danh sách SKU/tồn kho.",
        "permission": "read",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string"},
            },
            "required": ["product_id"],
        },
    },
    {
        "name": "check_sku_stock",
        "description": "Kiểm tra tồn kho hiện tại của một biến thể SKU cụ thể.",
        "permission": "read",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sku_id": {"type": "string"},
            },
            "required": ["sku_id"],
        },
    },
    {
        "name": "recommend_size",
        "description": "Tư vấn size dựa trên số đo cơ thể, giới tính và form dáng sản phẩm theo bảng size nội bộ.",
        "permission": "read",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string"},
                "category": {"type": "string"},
                "gender": {"type": "string", "enum": ["male", "female"], "default": "male"},
                "fit": {"type": "string", "enum": ["slim", "regular", "oversize"], "default": "regular"},
                "height_cm": {"type": "integer"},
                "weight_kg": {"type": "integer"},
                "chest_cm": {"type": "integer"},
                "waist_cm": {"type": "integer"},
                "hip_cm": {"type": "integer"},
                "prefer_loose": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "get_cart",
        "description": "Xem giỏ hàng và trạng thái thanh toán hiện tại của phiên hội thoại.",
        "permission": "read",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
            },
            "required": ["session_id"],
        },
    },
    {
        "name": "lookup_order",
        "description": "Tra cứu thông tin đơn hàng theo mã ORD-YYYYMMDD-XXXXXX.",
        "permission": "read",
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "get_promos",
        "description": "Xem danh sách mã giảm giá đang hoạt động và điều kiện miễn phí vận chuyển từ hệ thống.",
        "permission": "read",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "cart_upsert",
        "description": "Thêm hoặc cập nhật số lượng SKU trong giỏ hàng (yêu cầu qty >= 0).",
        "permission": "write",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
                "sku_id": {"type": "string"},
                "qty": {"type": "integer", "minimum": 0},
                "additive": {"type": "boolean", "default": True},
                "idempotency_key": {"type": "string", "description": "Khóa chống lặp tác dụng phụ khi retry"},
            },
            "required": ["session_id", "sku_id", "qty"],
        },
    },
    {
        "name": "apply_promo",
        "description": "Áp dụng mã khuyến mãi hợp lệ cho giỏ hàng hiện tại.",
        "permission": "write",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
                "code": {"type": "string"},
                "idempotency_key": {"type": "string", "description": "Khóa chống lặp tác dụng phụ khi retry"},
            },
            "required": ["session_id", "code"],
        },
    },
    {
        "name": "prepare_checkout",
        "description": "Chuyển giỏ hàng sang bước review/confirm và sinh confirm_token để người dùng xác nhận thanh toán.",
        "permission": "write",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
                "idempotency_key": {"type": "string", "description": "Khóa chống lặp tác dụng phụ khi retry"},
            },
            "required": ["session_id"],
        },
    },
    {
        "name": "create_order",
        "description": "Tạo đơn hàng và trừ tồn kho theo SKU. BẮT BUỘC có confirm_token từ bước xác nhận người dùng.",
        "permission": "write",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
                "confirm_token": {"type": "string"},
                "customer_name": {"type": "string"},
                "customer_phone": {"type": "string"},
                "shipping_address": {"type": "string"},
                "idempotency_key": {"type": "string", "description": "Khóa chống tạo đơn trùng khi retry"},
            },
            "required": ["session_id", "confirm_token"],
        },
    },
]

TOOL_PERMISSION_MAP: Dict[str, str] = {t["name"]: t["permission"] for t in MCP_TOOLS}

MCP_RESOURCES: List[Dict[str, Any]] = [
    {
        "uri": "sales://promos",
        "name": "Active Promo Codes & Shipping Rules",
        "description": "Danh sách mã giảm giá đang hoạt động từ SQLite và ngưỡng miễn phí vận chuyển.",
        "mimeType": "application/json",
    },
    {
        "uri": "sales://size-guide",
        "name": "Size Guide",
        "description": "Hướng dẫn chọn size quần áo và quy tắc điều chỉnh theo form dáng.",
        "mimeType": "text/markdown",
    },
]
