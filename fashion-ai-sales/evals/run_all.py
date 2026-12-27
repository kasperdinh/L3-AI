#!/usr/bin/env python3
"""Unified G1–G9 evaluation runner supporting offline, live, and per-module execution.

Usage:
  apps/backend/.venv/bin/python evals/run_all.py --mode offline
  apps/backend/.venv/bin/python evals/run_all.py --mode live
  apps/backend/.venv/bin/python evals/run_all.py --suite g9
"""
from __future__ import annotations

import argparse
import datetime
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

EVALS_DIR = Path(__file__).resolve().parent
if str(EVALS_DIR) not in sys.path:
    sys.path.insert(0, str(EVALS_DIR))

from common import (  # noqa: E402
    BACKEND_DIR,
    FRONTEND_DIR,
    PROJECT_ROOT,
    REPORTS_DIR,
    SUBMISSIONS_DIR,
    SUITES_DIR,
    bootstrap_paths,
    write_json,
)

bootstrap_paths()

from app.config import load_settings  # noqa: E402

REPORT_JSON = REPORTS_DIR / "suite-summary.json"
REPORT_MD = REPORTS_DIR / "suite-summary.md"


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _run_step(
    name: str,
    module: str,
    cmd: List[str],
    cwd: Path,
    timeout_s: int,
) -> Dict[str, Any]:
    print(f"\n==> [{module}] {name}", flush=True)
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        duration_s = round(time.perf_counter() - t0, 2)
        tail = "\n".join((proc.stdout + ("\n" + proc.stderr if proc.stderr else "")).strip().splitlines()[-12:])
        status = "PASS" if proc.returncode == 0 else "FAIL"
        print(f"    [{status}] {duration_s}s (exit={proc.returncode})", flush=True)
        return {
            "name": name,
            "module": module,
            "status": status,
            "exit_code": proc.returncode,
            "duration_s": duration_s,
            "output_tail": tail,
        }
    except subprocess.TimeoutExpired:
        duration_s = round(time.perf_counter() - t0, 2)
        print(f"    [TIMEOUT] {duration_s}s (limit={timeout_s}s)", flush=True)
        return {
            "name": name,
            "module": module,
            "status": "TIMEOUT",
            "exit_code": -1,
            "duration_s": duration_s,
            "output_tail": f"Timed out after {timeout_s}s",
        }


def _extract_metrics(mode: str) -> Dict[str, Any]:
    metrics: Dict[str, Any] = {}

    skill = _read_json(REPORTS_DIR / "g2-skill.json")
    if skill:
        t = skill.get("triggers_s03") or {}
        o = skill.get("outcome_vs_baseline_s04") or {}
        metrics["G2_skill"] = {
            "release_gate_passed": skill.get("release_gate_passed"),
            "triggers": f"{t.get('passed')}/{t.get('total')} (P={t.get('precision')}, R={t.get('recall')})",
            "outcome_vs_baseline": f"{o.get('no_skill_baseline_passed')}/{o.get('total_cases')} -> {o.get('with_skill_passed')}/{o.get('total_cases')}",
        }

    tool = _read_json(REPORTS_DIR / "g3-tool-mcp.json")
    if tool:
        metrics["G3_tool_mcp"] = {
            "passed": tool.get("passed"),
            "total": tool.get("total"),
            "all_write_tools_have_idempotency_key": tool.get("all_write_tools_have_idempotency_key"),
            "secret_redaction_passed": tool.get("secret_redaction_passed"),
        }

    ts = _read_json(REPORTS_DIR / "g3-tool-selection.json")
    if ts:
        metrics["G3_tool_selection_live"] = {
            "passed": ts.get("passed"),
            "total": ts.get("total"),
            "accuracy": ts.get("accuracy"),
        }

    off = _read_json(REPORTS_DIR / "g4-agent-e2e-offline.json")
    if off:
        metrics["G4_agent_offline"] = {
            "pass_rate": f"{off.get('passed')}/{off.get('total')} ({round((off.get('pass_rate') or 0) * 100, 1)}%)",
            "latency_p50_ms": off.get("latency_p50_ms"),
            "latency_p95_ms": off.get("latency_p95_ms"),
            "rag_accuracy": (off.get("rag_metrics") or {}).get("accuracy"),
        }

    mv = _read_json(REPORTS_DIR / "g5-multi-vs-single.json")
    if mv:
        metrics["G5_multi_agent"] = {
            "avg_token_savings_pct": mv.get("avg_token_savings_pct"),
            "routing_accuracy": mv.get("routing_accuracy"),
            "write_tool_isolated_to_order_only": mv.get("write_tool_isolated_to_order_only"),
        }

    cal = _read_json(REPORTS_DIR / "g6-evaluator-calibration.json")
    if cal:
        metrics["G6_calibration"] = {
            "agreement": cal.get("agreement"),
            "f1": cal.get("f1"),
            "cohen_kappa": cal.get("cohen_kappa"),
        }

    wf = _read_json(REPORTS_DIR / "g7-workflow.json")
    if wf:
        metrics["G7_workflow"] = {
            "w01_all_assertions_passed": wf.get("w01_all_assertions_passed"),
            "w02_quality_vs_cost": wf.get("w02_quality_vs_cost"),
        }

    hr = _read_json(SUBMISSIONS_DIR / "g8-harness" / "h01-h02-harness-logs.json")
    if hr:
        metrics["G8_harness"] = {"all_assertions_passed": hr.get("all_assertions_passed")}

    rag = _read_json(REPORTS_DIR / "g9-rag.json")
    if rag:
        metrics["G9_rag"] = {
            "passed": f"{rag.get('passed')}/{rag.get('total')}",
            "retrieval_metrics": rag.get("retrieval_metrics"),
            "generation_metrics": rag.get("generation_metrics"),
        }

    eff_live = _read_json(REPORTS_DIR / "g1-effort-sweep-live.json")
    if mode == "live" and eff_live:
        metrics["G1_effort_sweep_live"] = eff_live.get("sweep")

    mt = _read_json(REPORTS_DIR / "g4-multi-trial.json")
    if mt and mt.get("mode") == "live":
        metrics["G4_multi_trial_live"] = {
            "model": mt.get("model"),
            "k": mt.get("k"),
            "tasks": mt.get("tasks"),
            "mean_pass_at_k": mt.get("mean_pass_at_k"),
            "mean_pass_hat_k": mt.get("mean_pass_hat_k"),
        }

    live = _read_json(REPORTS_DIR / "g4-agent-e2e-live.json")
    if live:
        failed_ids = [r["id"] for r in (live.get("results") or []) if not r.get("passed")]
        metrics["G4_G9_agent_live"] = {
            "passed": f"{live.get('passed')}/{live.get('total')} ({round((live.get('pass_rate') or 0) * 100, 1)}%)",
            "avg_tokens": live.get("avg_tokens"),
            "latency_p50_ms": live.get("latency_p50_ms"),
            "latency_p95_ms": live.get("latency_p95_ms"),
            "rag_metrics": live.get("rag_metrics"),
            "by_category": live.get("by_category"),
            "failed_ids": failed_ids,
        }

    return metrics


def _render_markdown(report: Dict[str, Any]) -> str:
    lines: List[str] = [
        f"# G1–G9 Evaluation Summary ({report['mode']}, suite=`{report['suite']}`)",
        "",
        f"- **Generated at:** `{report['generated_at']}`",
        f"- **Fast model:** `{report['models']['fast']['model']}` (`{report['models']['fast']['base_url']}`)",
        f"- **Balanced model:** `{report['models']['balanced']['model']}` (`{report['models']['balanced']['base_url']}`)",
        f"- **Summary:** **{report['passed_steps']}/{report['total_steps']} steps passed** | Duration: `{report['total_duration_s']}s`",
        "",
        "| Module | Step | Status | Exit | Duration |",
        "| --- | --- | --- | --- | --- |",
    ]
    for st in report["steps"]:
        lines.append(
            f"| {st['module']} | {st['name']} | **{st['status']}** | `{st['exit_code']}` | `{st['duration_s']}s` |"
        )
    lines.extend(["", "## Metrics", "", "```json", json.dumps(report["metrics"], ensure_ascii=False, indent=2), "```", ""])
    failed = [st for st in report["steps"] if st["status"] != "PASS"]
    if failed:
        lines.extend(["## Failed Steps (tail)", ""])
        for st in failed:
            lines.extend([f"### {st['module']} — {st['name']} (`{st['status']}`)", "```text", st["output_tail"], "```", ""])
    return "\n".join(lines)


def _build_plan(
    py: str,
    mode: str,
    suite: str,
    skip_frontend: bool,
) -> List[tuple[str, str, str, List[str], Path, int]]:
    # (group_key, step_name, label, cmd, cwd, timeout_s)
    steps: List[tuple[str, str, str, List[str], Path, int]] = [
        ("core", "pytest -v", "Core-BE", [py, "-m", "pytest", "-v"], BACKEND_DIR, 120),
    ]
    if not skip_frontend:
        steps.append(
            (
                "core",
                "tsc --noEmit && npm run build",
                "Core-FE",
                ["bash", "-lc", "npx tsc --noEmit --noUnusedLocals --noUnusedParameters && npm run build"],
                FRONTEND_DIR,
                120,
            )
        )
    steps.extend(
        [
            ("g1", "g1_effort_sweep (offline)", "G1", [py, str(SUITES_DIR / "g1_effort_sweep.py"), "--mode", "offline"], PROJECT_ROOT, 60),
            ("g2", "g2_skill", "G2", [py, str(SUITES_DIR / "g2_skill.py")], PROJECT_ROOT, 60),
            ("g3", "g3_tool_mcp", "G3", [py, str(SUITES_DIR / "g3_tool_mcp.py")], PROJECT_ROOT, 60),
            ("g4", "g4_agent_e2e (offline)", "G4", [py, str(SUITES_DIR / "g4_agent_e2e.py"), "--mode", "offline"], PROJECT_ROOT, 120),
            ("g5", "g5_multi_vs_single", "G5", [py, str(SUITES_DIR / "g5_multi_vs_single.py")], PROJECT_ROOT, 60),
            ("g6", "g6_evaluator_loop", "G6", [py, str(SUITES_DIR / "g6_evaluator_loop.py")], PROJECT_ROOT, 60),
            ("g6", "g6_calibrate_evaluator", "G6", [py, str(SUITES_DIR / "g6_calibrate_evaluator.py")], PROJECT_ROOT, 60),
            ("g7", "g7_workflow", "G7", [py, str(SUITES_DIR / "g7_workflow.py")], PROJECT_ROOT, 60),
            ("g8", "g8_harness", "G8", [py, str(SUITES_DIR / "g8_harness.py")], PROJECT_ROOT, 60),
            ("g9", "g9_rag (2-tier)", "G9", [py, str(SUITES_DIR / "g9_rag.py")], PROJECT_ROOT, 60),
        ]
    )
    if mode == "live":
        steps.extend(
            [
                ("g1", "g1_effort_sweep (live)", "G1-Live", [py, str(SUITES_DIR / "g1_effort_sweep.py"), "--mode", "live", "--limit", "4", "--out", str(REPORTS_DIR / "g1-effort-sweep-live.json")], PROJECT_ROOT, 360),
                ("g3", "g3_tool_selection (live)", "G3-Live", [py, str(SUITES_DIR / "g3_tool_selection.py")], PROJECT_ROOT, 240),
                ("g4", "g4_multi_trial (live, k=3)", "G4-Live", [py, str(SUITES_DIR / "g4_multi_trial.py"), "--mode", "live", "--k", "3"], PROJECT_ROOT, 360),
                ("g4", "g4_agent_e2e (live, 20 tasks)", "G4-G9-Live", [py, str(SUITES_DIR / "g4_agent_e2e.py"), "--mode", "live"], PROJECT_ROOT, 900),
            ]
        )
    if suite == "all":
        return steps
    return [st for st in steps if st[0] == suite]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run organized G1–G9 evaluation suites.")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument(
        "--suite",
        choices=["all", "core", "g1", "g2", "g3", "g4", "g5", "g6", "g7", "g8", "g9"],
        default="all",
    )
    parser.add_argument("--skip-frontend", action="store_true")
    args = parser.parse_args()

    settings = load_settings()
    plan = _build_plan(sys.executable, args.mode, args.suite, args.skip_frontend)

    started = time.perf_counter()
    results = [_run_step(name, label, cmd, cwd, timeout_s) for _, name, label, cmd, cwd, timeout_s in plan]
    total_duration = round(time.perf_counter() - started, 2)
    passed_steps = sum(1 for r in results if r["status"] == "PASS")

    report: Dict[str, Any] = {
        "mode": args.mode,
        "suite": args.suite,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "models": {
            "fast": {
                "provider": settings.fast.provider,
                "model": settings.fast.model,
                "base_url": settings.fast.base_url,
            },
            "balanced": {
                "provider": settings.balanced.provider,
                "model": settings.balanced.model,
                "base_url": settings.balanced.base_url,
            },
        },
        "total_steps": len(results),
        "passed_steps": passed_steps,
        "failed_steps": len(results) - passed_steps,
        "total_duration_s": total_duration,
        "steps": results,
        "metrics": _extract_metrics(args.mode),
    }

    if args.suite == "all":
        write_json(REPORT_JSON, report)
        REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
        REPORT_MD.write_text(_render_markdown(report), encoding="utf-8")

    print(f"\n=== Eval Suite ({args.mode}, {args.suite}): {passed_steps}/{len(results)} passed in {total_duration}s ===")
    if args.suite == "all":
        print(f"JSON: {REPORT_JSON}")
        print(f"MD  : {REPORT_MD}")
    return 0 if passed_steps == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
