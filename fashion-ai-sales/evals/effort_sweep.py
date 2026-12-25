#!/usr/bin/env python3
"""Effort sweep across routing profiles (PE 07 / PE 08).

Evaluates low / medium / high reasoning profiles per route and outputs
`evals/effort-sweep-results.json`. Supports deterministic `--mode offline`
and real LLM `--mode live` against configured `.env` tiers.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import load_settings  # noqa: E402
from app.db.repository import SalesRepository  # noqa: E402
from app.db.seed import seed_database  # noqa: E402
from app.harness.loader import FileLoader, wrap_user_query  # noqa: E402
from app.harness.orchestrator import OrchestratorRuntime, ROUTE_REASONING_PROFILE, extract_tagged_answer  # noqa: E402
from app.llm.adapter import TieredLLMRouter  # noqa: E402
from app.llm.types import LLMMessage  # noqa: E402

TASKS_PATH = Path(__file__).resolve().parent / "tasks.jsonl"
OUT_PATH = Path(__file__).resolve().parent / "effort-sweep-results.json"

EFFORT_PROFILES: Dict[str, Dict[str, Any]] = {
    "low": {"max_tokens": 500, "temperature": 0.0, "tagged_reasoning": False},
    "medium": {"max_tokens": 900, "temperature": 0.0, "tagged_reasoning": True},
    "high": {"max_tokens": 1400, "temperature": 0.0, "tagged_reasoning": True},
}


def load_tasks(path: Path = TASKS_PATH) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_offline_sweep(tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Deterministic profile audit verifying routing effort configs and tagged-reasoning extraction."""
    rows: List[Dict[str, Any]] = []
    sample_tagged = (
        "<thinking>Đối chiếu chính sách đổi trả 14 ngày từ kết quả RAG.</thinking>\n"
        "<answer>Bạn được đổi trả trong 14 ngày kể từ khi nhận hàng.</answer>"
    )
    answer_only, trace = extract_tagged_answer(sample_tagged)
    tagged_ok = ("<thinking>" not in answer_only) and (trace is not None) and ("14 ngày" in answer_only)

    for effort, cfg in EFFORT_PROFILES.items():
        assigned_routes = [r for r, p in ROUTE_REASONING_PROFILE.items() if p["effort"] == effort]
        rows.append(
            {
                "effort": effort,
                "config": cfg,
                "assigned_routes": assigned_routes,
                "tasks_covered": len(tasks),
                "tagged_reasoning_parser_ok": tagged_ok if cfg["tagged_reasoning"] else None,
            }
        )
    return {
        "mode": "offline",
        "selected_route_profiles": ROUTE_REASONING_PROFILE,
        "sweep": rows,
        "recommendation": {
            "orchestrator": "low (fast JSON routing, no <thinking> overhead)",
            "order": "low (deterministic tool execution)",
            "policy": "medium (tagged <thinking>/<answer> only for auditable policy traces)",
            "advisor": "medium (balanced recommendation quality & latency)",
        },
    }


def run_live_sweep(tasks: List[Dict[str, Any]], limit: int = 6) -> Dict[str, Any]:
    """Run live orchestrator routing across low/medium/high effort configs."""
    subset = tasks[:limit]
    loader = FileLoader()
    orch_def = loader.load_agent("orchestrator")
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "sweep.db"
        seed_database(db_path)
        _ = SalesRepository(db_path)
        settings = load_settings(db_path_override=db_path)
        llm = TieredLLMRouter(settings).get_for_agent("orchestrator", fallback_tier="fast")

        rows: List[Dict[str, Any]] = []
        for effort, cfg in EFFORT_PROFILES.items():
            sys_prompt = orch_def.instructions
            if cfg["tagged_reasoning"]:
                sys_prompt += (
                    "\n\nTrình bày suy luận ngắn trong <thinking>...</thinking> rồi đặt JSON kết quả trong <answer>...</answer>."
                )
            valid = 0
            latencies: List[float] = []
            tokens: List[int] = []
            for task in subset:
                t0 = time.perf_counter()
                resp = llm.complete(
                    system_prompt=sys_prompt,
                    messages=[LLMMessage(role="user", content=wrap_user_query(task["query"]))],
                    tools=None,
                    temperature=float(cfg["temperature"]),
                    max_tokens=int(cfg["max_tokens"]),
                )
                latencies.append((time.perf_counter() - t0) * 1000)
                tokens.append(resp.usage.total_tokens)
                answer, _ = extract_tagged_answer(resp.content)
                parsed, _ = OrchestratorRuntime._parse_plan_with_intent(answer)
                if parsed is not None:
                    valid += 1
            rows.append(
                {
                    "effort": effort,
                    "config": cfg,
                    "schema_valid": f"{valid}/{len(subset)}",
                    "avg_tokens": round(statistics.mean(tokens), 1) if tokens else 0.0,
                    "avg_latency_ms": round(statistics.mean(latencies), 1) if latencies else 0.0,
                }
            )
    return {
        "mode": "live",
        "template_id": orch_def.template_id,
        "template_version": orch_def.version,
        "template_hash": orch_def.content_hash,
        "selected_route_profiles": ROUTE_REASONING_PROFILE,
        "sweep": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run reasoning effort sweep per route (PE 07 / PE 08).")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--limit", type=int, default=6)
    parser.add_argument("--out", type=Path, default=OUT_PATH)
    args = parser.parse_args()

    tasks = load_tasks()
    report = run_offline_sweep(tasks) if args.mode == "offline" else run_live_sweep(tasks, limit=args.limit)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
