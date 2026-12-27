from __future__ import annotations

from app.llm.types import ToolSpec

POLICY_DOCS_TOOL_SPEC = ToolSpec(
    name="search_policy_docs",
    description="Truy xuất tài liệu nội bộ docs/ (đổi trả, bảo hành, giao hàng, khuyến mãi, chất liệu, bảo quản, phối đồ, bảng size). Trả về abstain=true nếu không đủ thông tin.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Câu hỏi hoặc từ khóa cần tra cứu"},
            "top_k": {"type": "integer", "default": 3},
            "doc_type": {
                "type": "string",
                "enum": ["size_guide", "fabric_care", "styling", "policy", "shipping_faq"],
            },
        },
        "required": ["query"],
    },
    permission="read",
)

LOAD_SKILL_TOOL_SPEC = ToolSpec(
    name="load_skill",
    description="Nạp hướng dẫn chi tiết (Tier-2 SKILL.md) của một skill trong <available_skills> khi thực sự cần.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Tên skill (vd: size-advisor, outfit-pairing, checkout-guard)"},
        },
        "required": ["name"],
    },
    permission="read",
)

SAVE_USER_MEMORY_TOOL_SPEC = ToolSpec(
    name="save_user_memory",
    description="Cập nhật sở thích hoặc số đo dài hạn của khách hàng theo session hiện tại (ghi đè thay vì nối đuôi, cấm lưu mật khẩu/API key).",
    parameters={
        "type": "object",
        "properties": {
            "key": {"type": "string", "description": "Khóa ngắn (vd: preferred_fit, height_cm, weight_kg, favorite_color)"},
            "value": {"type": "string", "description": "Giá trị cần nhớ"},
            "source": {"type": "string", "default": "user_chat"},
        },
        "required": ["key", "value"],
    },
    permission="write",
)

GET_USER_MEMORY_TOOL_SPEC = ToolSpec(
    name="get_user_memory",
    description="Đọc bộ nhớ dài hạn (số đo/sở thích kèm source & updated_at) của khách hàng trong session hiện tại.",
    parameters={"type": "object", "properties": {}},
    permission="read",
)

READ_SKILL_RESOURCE_TOOL_SPEC = ToolSpec(
    name="read_skill_resource",
    description="Đọc tài liệu tham chiếu (Tier-3) bên trong references/ hoặc assets/ của một skill đã nạp.",
    parameters={
        "type": "object",
        "properties": {
            "skill_name": {"type": "string", "description": "Tên skill"},
            "path": {"type": "string", "description": "Đường dẫn tương đối (vd: references/fit-and-edge-cases.md)"},
        },
        "required": ["skill_name", "path"],
    },
    permission="read",
)
