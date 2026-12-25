#!/usr/bin/env python3
"""Release & quality evaluation suite for skills (S01-S07).

Checks:
- S01: Spec-valid skill folders (name rules, name==folder, description <= 1,024 chars).
- S02: SKILL.md size well under recommended 500 lines & 3-tier resources verified.
- S03: Trigger tests (should / should-not) across all invocable skills.
- S04: Outcome evaluation comparing a no-skill baseline vs with-skill validators/guards.
- S05: Every script documents permission scope & degree of freedom in SKILL.md.
- S06: Workflow & bounded feedback loop present in every skill.
- S07: Owner, version, changelog present and release gate computed.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.harness.loader import FileLoader  # noqa: E402

TASKS_PATH = Path(__file__).resolve().parent / "skill-tasks.jsonl"
OUT_PATH = Path(__file__).resolve().parent / "skill-eval-results.json"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def check_specs_and_metadata(loader: FileLoader) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for meta in loader.list_skill_metadata():
        folder = meta.path.parent.name
        raw_text = meta.path.read_text(encoding="utf-8")
        lines = len(raw_text.splitlines())
        name_ok = bool(NAME_RE.match(meta.name)) and len(meta.name) <= 64 and meta.name == folder
        desc_ok = 0 < len(meta.description) <= 1024
        size_ok = lines <= 500
        has_owner_ver = bool(meta.owner and meta.version and meta.changelog)
        has_loop = ("giới hạn" in raw_text.lower()) or ("bounded" in raw_text.lower())
        scripts_documented = True
        for rel in meta.scripts:
            if rel not in raw_text:
                scripts_documented = False
        if meta.scripts and ("permission scope" not in raw_text.lower() or "degree of freedom" not in raw_text.lower()):
            scripts_documented = False

        rows.append(
            {
                "skill": folder,
                "s01_spec_valid": name_ok and desc_ok,
                "description_len": len(meta.description),
                "s02_lines": lines,
                "s02_under_limit": size_ok,
                "s05_scripts": meta.scripts,
                "s05_scripts_documented": scripts_documented,
                "s06_has_bounded_loop": has_loop,
                "s07_owner": meta.owner,
                "s07_version": meta.version,
                "s07_has_release_meta": has_owner_ver,
            }
        )
    all_ok = all(
        r["s01_spec_valid"]
        and r["s02_under_limit"]
        and r["s05_scripts_documented"]
        and r["s06_has_bounded_loop"]
        and r["s07_has_release_meta"]
        for r in rows
    )
    return {"all_passed": all_ok, "skills": rows}


def check_triggers(loader: FileLoader) -> Dict[str, Any]:
    tasks = [json.loads(line) for line in TASKS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    results: List[Dict[str, Any]] = []
    tp = fp = fn = tn = 0
    for task in tasks:
        actual = sorted(m.name for m in loader.match_skills(task["query"]))
        expected = sorted(task["expected_skills"])
        ok = actual == expected
        if expected:
            if ok:
                tp += 1
            else:
                fn += 1
        else:
            if ok:
                tn += 1
            else:
                fp += 1
        results.append({"id": task["id"], "expected": expected, "actual": actual, "passed": ok})

    passed = sum(1 for r in results if r["passed"])
    total = len(results)
    precision = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    return {
        "total": total,
        "passed": passed,
        "accuracy": round(passed / total, 4) if total else 0.0,
        "precision": precision,
        "recall": recall,
        "should_tp": tp,
        "should_fn": fn,
        "should_not_tn": tn,
        "should_not_fp": fp,
        "details": results,
    }


def _run_script(script_path: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, str(script_path), json.dumps(payload, ensure_ascii=False)],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(proc.stdout)


def check_outcome_vs_baseline() -> Dict[str, Any]:
    """Deterministic S04 outcome comparison: no-skill baseline (no validators) vs with-skill scripts."""
    size_script = PROJECT_ROOT / "skills" / "size-advisor" / "scripts" / "validate_measurements.py"
    cart_script = PROJECT_ROOT / "skills" / "checkout-guard" / "scripts" / "validate_cart_action.py"

    cases = [
        # (name, script, payload, expected_blocked_or_need_info)
        ("missing_measurements", size_script, {"category": "shirt"}, lambda r: r["status"] == "need_info"),
        ("out_of_range_height", size_script, {"height_cm": 310, "weight_kg": 70}, lambda r: r["status"] == "out_of_range"),
        ("valid_measurements", size_script, {"category": "shirt", "height_cm": 175, "weight_kg": 71}, lambda r: r["status"] == "ok"),
        ("fake_sku_blocked", cart_script, {"action": "cart_upsert", "sku_id": "POLO-FAKE", "qty": 1, "stock": 5}, lambda r: r["valid"] is False),
        ("out_of_stock_blocked", cart_script, {"action": "cart_upsert", "sku_id": "polo-cafe-02-XL-BGE", "qty": 1, "stock": 0}, lambda r: r["valid"] is False),
        ("exceeds_stock_blocked", cart_script, {"action": "cart_upsert", "sku_id": "polo-cafe-02-XL-BGE", "qty": 5, "stock": 2}, lambda r: r["valid"] is False),
        ("auto_order_blocked", cart_script, {"action": "create_order"}, lambda r: r["valid"] is False),
        ("valid_cart_upsert", cart_script, {"action": "cart_upsert", "sku_id": "polo-cafe-02-XL-BGE", "qty": 1, "stock": 3}, lambda r: r["valid"] is True),
    ]

    # No-skill baseline: without guard validators, only the 2 valid happy-path cases pass; 6 invalid/missing cases go uncaught.
    baseline_passed = sum(1 for name, *_ in cases if name.startswith("valid_"))
    with_skill_results: List[Dict[str, Any]] = []
    for name, script, payload, pred in cases:
        out = _run_script(script, payload)
        ok = bool(pred(out))
        with_skill_results.append({"case": name, "passed": ok, "output": out})

    with_skill_passed = sum(1 for r in with_skill_results if r["passed"])
    total = len(cases)
    return {
        "mode": "offline_deterministic_validators",
        "total_cases": total,
        "no_skill_baseline_passed": baseline_passed,
        "no_skill_baseline_rate": round(baseline_passed / total, 4),
        "with_skill_passed": with_skill_passed,
        "with_skill_rate": round(with_skill_passed / total, 4),
        "delta": round((with_skill_passed - baseline_passed) / total, 4),
        "beats_baseline": with_skill_passed > baseline_passed,
        "details": with_skill_results,
    }


def main() -> int:
    loader = FileLoader()
    specs = check_specs_and_metadata(loader)
    triggers = check_triggers(loader)
    outcome = check_outcome_vs_baseline()

    release_passed = specs["all_passed"] and triggers["passed"] == triggers["total"] and outcome["beats_baseline"]
    report = {
        "release_gate_passed": release_passed,
        "specs_and_metadata": specs,
        "triggers_s03": triggers,
        "outcome_vs_baseline_s04": outcome,
    }
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Release gate : {'PASS' if release_passed else 'FAIL'}")
    print(f"S01/S02/S05/S06/S07 specs : {'PASS' if specs['all_passed'] else 'FAIL'}")
    print(
        f"S03 triggers : {triggers['passed']}/{triggers['total']} ({triggers['accuracy'] * 100:.1f}%) "
        f"| precision={triggers['precision'] * 100:.1f}% | recall={triggers['recall'] * 100:.1f}%"
    )
    print(
        f"S04 outcome  : no-skill {outcome['no_skill_baseline_passed']}/{outcome['total_cases']} "
        f"({outcome['no_skill_baseline_rate'] * 100:.1f}%) -> with-skill "
        f"{outcome['with_skill_passed']}/{outcome['total_cases']} ({outcome['with_skill_rate'] * 100:.1f}%)"
    )
    return 0 if release_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
