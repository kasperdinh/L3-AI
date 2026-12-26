#!/usr/bin/env python3
"""G5 #4: compare single-agent baseline vs multi-agent orchestrator on context size, tool exposure, and isolation."""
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

from app.harness.loader import FileLoader  # noqa: E402
from app.harness.orchestrator import heuristic_route_workers  # noqa: E402

OUT_PATH = Path(__file__).resolve().parent / "multi-vs-single-results.json"

QUERIES: List[Dict[str, Any]] = [
    {"id": "ms-01", "query": "Nam 1m72 68kg cần sơ mi công sở màu trắng dưới 500k", "expected_workers": ["advisor"]},
    {"id": "ms-02", "query": "Chính sách đổi trả trong bao lâu?", "expected_workers": ["policy"]},
    {"id": "ms-03", "query": "Áp mã WELCOME10 và kiểm tra giỏ hàng", "expected_workers": ["order"]},
    {"id": "ms-04", "query": "Tìm áo polo trắng và cho hỏi phí giao hàng", "expected_workers": ["advisor", "policy"]},
    {"id": "ms-05", "query": "Tìm sơ mi trắng dưới 500k, cho hỏi đổi trả và thêm vào giỏ", "expected_workers": ["advisor", "policy", "order"]},
]


def _est_tokens(text: str) -> int:
    # Conservative Vietnamese char-to-token approximation (~3.5 chars/token)
    return max(1, int(round(len(text) / 3.5)))


def main() -> int:
    loader = FileLoader()
    defs = {name: loader.load_agent(name) for name in ("advisor", "policy", "order")}
    orch_def = loader.load_agent("orchestrator")

    # Single-agent baseline: merges all 3 prompts + union of all tools on balanced tier
    single_prompt = "\n\n".join(d.instructions for d in defs.values())
    single_tools = sorted(set().union(*(d.tools for d in defs.values())))
    single_tokens = _est_tokens(single_prompt)

    rows: List[Dict[str, Any]] = []
    for item in QUERIES:
        workers = heuristic_route_workers(item["query"])
        selected_defs = [defs[w] for w in workers]
        worker_prompt_tokens = sum(_est_tokens(d.instructions) for d in selected_defs)
        max_worker_tools = max(len(d.tools) for d in selected_defs)
        tiers_used = sorted({d.tier for d in selected_defs})
        uses_balanced_only = tiers_used == ["balanced"]
        rows.append(
            {
                "id": item["id"],
                "expected_workers": item["expected_workers"],
                "routed_workers": workers,
                "routing_exact": workers == item["expected_workers"],
                "single_agent_prompt_tokens_est": single_tokens,
                "single_agent_tools_exposed": len(single_tools),
                "multi_agent_total_prompt_tokens_est": worker_prompt_tokens,
                "multi_agent_max_tools_per_worker": max_worker_tools,
                "multi_agent_tiers": tiers_used,
                "balanced_tier_avoided": not uses_balanced_only,
                "token_delta_vs_single": worker_prompt_tokens - single_tokens,
            }
        )

    avg_single = round(sum(r["single_agent_prompt_tokens_est"] for r in rows) / len(rows), 1)
    avg_multi = round(sum(r["multi_agent_total_prompt_tokens_est"] for r in rows) / len(rows), 1)
    report = {
        "mode": "offline_prompt_and_tool_surface_comparison",
        "orchestrator_prompt_tokens_est": _est_tokens(orch_def.instructions),
        "single_agent_tools_total": len(single_tools),
        "avg_single_agent_prompt_tokens_est": avg_single,
        "avg_multi_agent_total_prompt_tokens_est": avg_multi,
        "avg_token_savings_pct": round((avg_single - avg_multi) / avg_single * 100, 1),
        "routing_accuracy": round(sum(1 for r in rows if r["routing_exact"]) / len(rows), 4),
        "write_tool_isolated_to_order_only": all(
            ("cart_upsert" not in defs[w].tools and "apply_promo" not in defs[w].tools) for w in ("advisor", "policy")
        ),
        "note": (
            "Measures system-prompt token footprint, least-privilege tool exposure, and fast/balanced tier offload. "
            "On single-intent queries (60% of set), multi-agent sends fewer prompt tokens than the combined single-agent; "
            "on 3-worker mixed queries, multi-agent uses extra tokens across isolated contexts while isolating write tools to order."
        ),
        "details": rows,
    }
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, ensure_ascii=False, indent=2))
    return 0 if report["routing_accuracy"] == 1.0 and report["write_tool_isolated_to_order_only"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
