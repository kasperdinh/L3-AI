#!/usr/bin/env python3
"""Read-only validator for cart/checkout actions (checkout-guard skill, S05).

Permission scope: read-only (stdlib only; no network, no filesystem/DB writes).
Degree of freedom: low (strict deterministic validation).
"""
from __future__ import annotations

import json
import re
import sys
from typing import Any, Dict, List

SKU_RE = re.compile(r"^[a-z0-9-]+-(?:S|M|L|XL|XXL|28|29|30|31|32|33|34)-[A-Z]{2,4}$")
PROMO_RE = re.compile(r"^[A-Z0-9]{4,20}$")


def validate_cart_action(payload: Dict[str, Any]) -> Dict[str, Any]:
    action = str(payload.get("action") or "").strip().lower()
    errors: List[str] = []

    if action == "create_order":
        if not payload.get("confirm_token"):
            errors.append("CONFIRM_REQUIRED: không được tạo đơn hàng khi thiếu confirm_token.")
        return {"valid": not errors, "action": action, "errors": errors}

    if action == "cart_upsert":
        sku_id = str(payload.get("sku_id") or "").strip()
        qty = payload.get("qty")
        stock = payload.get("stock")
        if not sku_id or not SKU_RE.match(sku_id):
            errors.append("INVALID_SKU: sku_id không đúng định dạng sản phẩm hợp lệ.")
        if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1:
            errors.append("INVALID_QTY: qty phải là số nguyên >= 1.")
        if isinstance(stock, int) and not isinstance(stock, bool):
            if stock <= 0:
                errors.append("OUT_OF_STOCK: SKU đã hết hàng (stock <= 0).")
            elif isinstance(qty, int) and not isinstance(qty, bool) and qty > stock:
                errors.append(f"EXCEEDS_STOCK: yêu cầu {qty} vượt tồn kho {stock}.")
        return {"valid": not errors, "action": action, "errors": errors}

    if action == "apply_promo":
        code = str(payload.get("code") or "").strip().upper()
        if not PROMO_RE.match(code):
            errors.append("INVALID_PROMO_FORMAT: mã khuyến mãi không đúng định dạng.")
        return {"valid": not errors, "action": action, "errors": errors}

    return {"valid": False, "action": action, "errors": [f"UNKNOWN_ACTION: '{action}'."]}


def main() -> int:
    raw = sys.stdin.read().strip() if len(sys.argv) < 2 else sys.argv[1]
    data = json.loads(raw) if raw else {}
    if not isinstance(data, dict):
        print(json.dumps({"valid": False, "errors": ["Input phải là JSON object."]}, ensure_ascii=False))
        return 1
    result = validate_cart_action(data)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
