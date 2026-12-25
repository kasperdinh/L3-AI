#!/usr/bin/env python3
"""Read-only validator for body measurements (size-advisor skill, S05).

Permission scope: read-only (stdlib only; no network, no filesystem/DB writes).
Degree of freedom: low (deterministic JSON validation).
"""
from __future__ import annotations

import json
import sys
from typing import Any, Dict, List

RANGES: Dict[str, tuple] = {
    "height_cm": (120, 220),
    "weight_kg": (30, 180),
    "chest_cm": (65, 145),
    "waist_cm": (50, 130),
    "hip_cm": (70, 150),
}


def validate_measurements(payload: Dict[str, Any]) -> Dict[str, Any]:
    errors: List[str] = []
    present: Dict[str, float] = {}
    for key, (lo, hi) in RANGES.items():
        val = payload.get(key)
        if val is None or val == "":
            continue
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            errors.append(f"{key} phải là số.")
            continue
        if not (lo <= val <= hi):
            errors.append(f"{key}={val} nằm ngoài khoảng hợp lệ [{lo}, {hi}].")
        else:
            present[key] = float(val)

    has_pair = ("height_cm" in present) and ("weight_kg" in present)
    category = str(payload.get("category") or "").lower()
    has_primary = ("chest_cm" in present) if category in ("shirt", "polo", "tshirt", "jacket", "blazer") else any(
        k in present for k in ("chest_cm", "waist_cm", "hip_cm")
    )

    if errors:
        return {"status": "out_of_range", "missing": [], "errors": errors}
    if not has_pair and not has_primary:
        missing = ["height_cm", "weight_kg"]
        return {"status": "need_info", "missing": missing, "errors": []}
    return {"status": "ok", "missing": [], "errors": [], "validated": present}


def main() -> int:
    raw = sys.stdin.read().strip() if len(sys.argv) < 2 else sys.argv[1]
    data = json.loads(raw) if raw else {}
    if not isinstance(data, dict):
        print(json.dumps({"status": "error", "errors": ["Input phải là JSON object."]}, ensure_ascii=False))
        return 1
    result = validate_measurements(data)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
