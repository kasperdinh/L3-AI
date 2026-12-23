from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


def _check_type(value: Any, expected: str) -> bool:
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "array":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    return True


def validate_tool_arguments(
    schema: Dict[str, Any],
    arguments: Dict[str, Any],
) -> Tuple[bool, Optional[str]]:
    """Validate tool call arguments against a JSON Schema subset (required, type, enum, minimum)."""
    if not isinstance(arguments, dict):
        return False, "Tham số tool phải là JSON object."

    required = schema.get("required") or []
    for field in required:
        if field not in arguments or arguments[field] is None:
            return False, f"Thiếu trường bắt buộc '{field}'."

    properties: Dict[str, Dict[str, Any]] = schema.get("properties") or {}
    errors: List[str] = []
    for key, value in arguments.items():
        if value is None or key not in properties:
            continue
        prop_schema = properties[key]
        expected_type = prop_schema.get("type")
        if expected_type and not _check_type(value, str(expected_type)):
            errors.append(f"Trường '{key}' phải có kiểu '{expected_type}'.")
            continue
        enum_vals = prop_schema.get("enum")
        if enum_vals and value not in enum_vals:
            errors.append(f"Trường '{key}'='{value}' không thuộc danh sách hợp lệ {enum_vals}.")
        if expected_type in ("integer", "number") and "minimum" in prop_schema:
            if value < prop_schema["minimum"]:
                errors.append(f"Trường '{key}' phải >= {prop_schema['minimum']}.")

    if errors:
        return False, " ".join(errors)
    return True, None
