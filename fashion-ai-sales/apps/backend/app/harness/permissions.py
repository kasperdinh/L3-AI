from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Literal, Optional

Decision = Literal["allow", "deny"]


@dataclass(frozen=True)
class PermissionResult:
    decision: Decision
    code: str = "ALLOWED"
    reason: str = ""


class PermissionGate:
    """Enforces tool allowlist and read/write authorization rules."""

    def __init__(self, tool_permissions: Dict[str, str]) -> None:
        self.tool_permissions = tool_permissions

    def check(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        allowed_tools: Optional[Iterable[str]] = None,
        allow_order_creation: bool = False,
    ) -> PermissionResult:
        if tool_name not in self.tool_permissions:
            return PermissionResult("deny", "UNKNOWN_TOOL", f"Tool '{tool_name}' chưa được đăng ký.")

        if allowed_tools is not None and tool_name not in set(allowed_tools):
            return PermissionResult("deny", "TOOL_NOT_ALLOWED", f"Agent hiện tại không có quyền gọi '{tool_name}'.")

        perm = self.tool_permissions[tool_name]
        if perm == "write" and tool_name == "create_order":
            if not allow_order_creation or not arguments.get("confirm_token"):
                return PermissionResult(
                    "deny",
                    "CONFIRM_REQUIRED",
                    "Không được tự động tạo đơn hàng trong chat. Vui lòng để người dùng bấm nút 'Xác nhận thanh toán'.",
                )

        return PermissionResult("allow")
