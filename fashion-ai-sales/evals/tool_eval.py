#!/usr/bin/env python3
"""G3 evaluation: tool schema validation, permission denials, idempotency keys, and trace secret redaction."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.harness.hooks import redact_secrets  # noqa: E402
from app.harness.permissions import PermissionGate  # noqa: E402
from app.harness.schema_validator import validate_tool_arguments  # noqa: E402
from mcp_server.schemas import MCP_TOOLS, TOOL_PERMISSION_MAP  # noqa: E402

TASKS_PATH = Path(__file__).resolve().parent / "tool-tasks.jsonl"
OUT_PATH = Path(__file__).resolve().parent / "tool-eval-results.json"


def main() -> int:
    schemas = {t["name"]: t["inputSchema"] for t in MCP_TOOLS}
    gate = PermissionGate(TOOL_PERMISSION_MAP)
    tasks = [json.loads(line) for line in TASKS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]

    rows: List[Dict[str, Any]] = []
    for task in tasks:
        schema_ok, schema_err = validate_tool_arguments(schemas[task["tool"]], task["args"])
        perm = gate.check(task["tool"], task["args"], allowed_tools=task["allowed"], allow_order_creation=False)
        ok = (schema_ok == task["expect_schema_ok"]) and (perm.decision == task["expect_perm"])
        rows.append(
            {
                "id": task["id"],
                "tool": task["tool"],
                "schema_ok": schema_ok,
                "schema_err": schema_err,
                "perm_decision": perm.decision,
                "perm_code": perm.code,
                "passed": ok,
            }
        )

    # Check idempotency_key declared on every write tool
    write_tools = [t for t in MCP_TOOLS if t["permission"] == "write"]
    all_writes_have_idem = all("idempotency_key" in (t["inputSchema"].get("properties") or {}) for t in write_tools)

    # Check secret redaction
    sample_trace = {"api_key": "sk-super-secret-12345678", "msg": "Bearer eyJhbGciOiJIUzI1NiJ9.abcdef"}
    scrubbed = redact_secrets(sample_trace)
    no_secret_leak = ("sk-super-secret" not in json.dumps(scrubbed)) and ("eyJhbGciOiJIUzI1NiJ9" not in json.dumps(scrubbed))

    passed = sum(1 for r in rows if r["passed"])
    total = len(rows)
    report = {
        "total": total,
        "passed": passed,
        "accuracy": round(passed / total, 4) if total else 0.0,
        "all_write_tools_have_idempotency_key": all_writes_have_idem,
        "secret_redaction_passed": no_secret_leak,
        "write_tools_checked": [t["name"] for t in write_tools],
        "results": rows,
    }
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Tool eval     : {passed}/{total} ({report['accuracy'] * 100:.1f}%)")
    print(f"Idempotency   : {'PASS' if all_writes_have_idem else 'FAIL'} ({len(write_tools)} write tools)")
    print(f"Secret redact : {'PASS' if no_secret_leak else 'FAIL'}")
    return 0 if (passed == total and all_writes_have_idem and no_secret_leak) else 1


if __name__ == "__main__":
    raise SystemExit(main())
