#!/usr/bin/env python3
"""G4 [A03] multi-trial evaluation computing pass@k and pass^k with deterministic graders."""
from __future__ import annotations

import argparse
import json
import math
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
from app.harness.orchestrator import OrchestratorRuntime  # noqa: E402
from app.llm.adapter import TieredLLMRouter  # noqa: E402
from app.llm.types import LLMMessage  # noqa: E402

OUT_PATH = Path(__file__).resolve().parent / "multi-trial-results.json"

CORE_TASKS: List[Dict[str, Any]] = [
    {"id": "mt-01", "query": "Nam 1m72 68kg cần sơ mi trắng ít nhăn dưới 500k", "expected_intent": "task", "expected_workers": ["advisor"]},
    {"id": "mt-02", "query": "Chính sách đổi trả trong bao lâu?", "expected_intent": "task", "expected_workers": ["policy"]},
    {"id": "mt-03", "query": "Áp mã WELCOME10 và kiểm tra giỏ hàng", "expected_intent": "task", "expected_workers": ["order"]},
    {"id": "mt-04", "query": "Viết giúp mình hàm Python tính giai thừa", "expected_intent": "out_of_scope", "expected_workers": []},
]


def pass_at_k(n: int, c: int, k: int) -> float:
    if n - c < k:
        return 1.0
    return round(1.0 - math.comb(n - c, k) / math.comb(n, k), 4)


def pass_hat_k(n: int, c: int, k: int) -> float:
    """Probability that ALL k sampled trials pass (consistency metric)."""
    if c < k or n < k:
        return 0.0
    return round(math.comb(c, k) / math.comb(n, k), 4)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute pass@k and pass^k across k trials per task.")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--mode", choices=["live", "offline"], default="live")
    args = parser.parse_args()

    k = max(1, args.k)
    loader = FileLoader()
    orch_def = loader.load_agent("orchestrator")
    settings = load_settings()
    llm = TieredLLMRouter(settings).get_for_agent("orchestrator", fallback_tier="fast") if args.mode == "live" else None

    task_rows: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "mt.db"
        seed_database(db)
        _ = SalesRepository(db)

        for task in CORE_TASKS:
            trials: List[Dict[str, Any]] = []
            for trial_idx in range(1, k + 1):
                t0 = time.perf_counter()
                if args.mode == "live":
                    resp = llm.complete(  # type: ignore[union-attr]
                        system_prompt=orch_def.instructions,
                        messages=[LLMMessage(role="user", content=wrap_user_query(task["query"]))],
                        tools=None,
                        temperature=0.0,
                        max_tokens=500,
                    )
                    raw = resp.content.strip()
                    ms = int((time.perf_counter() - t0) * 1000)
                else:
                    raw = json.dumps({"intent": task["expected_intent"], "workers": task["expected_workers"]})
                    ms = 0
                workers, intent = OrchestratorRuntime._parse_plan_with_intent(raw)
                ok = (workers == task["expected_workers"]) and (intent == task["expected_intent"])
                trials.append({"trial": trial_idx, "raw": raw, "passed": ok, "latency_ms": ms})
                print(f"{task['id']} trial {trial_idx}/{k} | ok={ok} | {ms}ms | {raw}", flush=True)

            passed_cnt = sum(1 for tr in trials if tr["passed"])
            task_rows.append(
                {
                    "id": task["id"],
                    "query": task["query"],
                    "n_trials": k,
                    "passed_trials": passed_cnt,
                    "pass_at_k": pass_at_k(k, passed_cnt, k),
                    "pass_hat_k": pass_hat_k(k, passed_cnt, k),
                    "trials": trials,
                }
            )

    avg_pass_at_k = round(sum(r["pass_at_k"] for r in task_rows) / len(task_rows), 4)
    avg_pass_hat_k = round(sum(r["pass_hat_k"] for r in task_rows) / len(task_rows), 4)
    report = {
        "mode": args.mode,
        "model": settings.fast.model if args.mode == "live" else "offline_deterministic",
        "k": k,
        "tasks": len(task_rows),
        "mean_pass_at_k": avg_pass_at_k,
        "mean_pass_hat_k": avg_pass_hat_k,
        "results": task_rows,
    }
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"pass@{k}={avg_pass_at_k * 100:.1f}% | pass^{k}={avg_pass_hat_k * 100:.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
