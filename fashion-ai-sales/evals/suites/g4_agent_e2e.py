#!/usr/bin/env python3
"""Evaluation runner for Mini AI Sales & Advisory (offline deterministic & live LLM modes)."""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

EVALS_DIR = Path(__file__).resolve().parents[1]
if str(EVALS_DIR) not in sys.path:
    sys.path.insert(0, str(EVALS_DIR))

from common import DATASETS_DIR, REPORTS_DIR, bootstrap_paths  # noqa: E402

bootstrap_paths()

from app.config import load_settings  # noqa: E402
from app.db.repository import DomainError, SalesRepository  # noqa: E402
from app.db.seed import seed_database  # noqa: E402
from app.harness.hooks import HookRunner  # noqa: E402
from app.harness.loader import FileLoader  # noqa: E402
from app.harness.orchestrator import OrchestratorRuntime, heuristic_route_workers  # noqa: E402
from app.llm.adapter import TieredLLMRouter  # noqa: E402
from app.llm.types import LLMMessage  # noqa: E402
from app.models import ChatRequest, ChatResponse  # noqa: E402
from app.rag.retriever import RAGRetriever  # noqa: E402

TASKS_PATH = DATASETS_DIR / "agent-e2e.jsonl"


def load_tasks(path: Path = TASKS_PATH) -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s:
            tasks.append(json.loads(s))
    return tasks


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


def eval_task_offline(
    task: Dict[str, Any],
    repo: SalesRepository,
    rag: RAGRetriever,
    loader: FileLoader,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    cat = task["category"]
    query = task["query"]
    expect = task["expect"]
    checks: List[Dict[str, Any]] = []

    def check(name: str, ok: bool, detail: Any = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # Routing check
    routed = heuristic_route_workers(query)
    if "workers" in expect:
        check("routing", all(w in routed for w in expect["workers"]), {"expected": expect["workers"], "actual": routed})

    # Skill trigger check (when specified)
    if "skills" in expect:
        matched_skills = [m.name for m in loader.match_skills(query)]
        expected_skills = expect["skills"]
        if expected_skills:
            check("skills", all(s in matched_skills for s in expected_skills), {"expected": expected_skills, "actual": matched_skills})
        else:
            check("skills_negative", matched_skills == [], {"actual": matched_skills})

    rag_abstained: Optional[bool] = None
    rag_expected_abstain: Optional[bool] = None
    if cat == "catalog":
        items = repo.search_products(**expect["filters"])
        if "exact_products" in expect:
            check("product_count", len(items) == expect["exact_products"], len(items))
        else:
            check("product_count", len(items) >= expect.get("min_products", 1), len(items))

    elif cat == "size":
        res = repo.recommend_size(**expect["size_input"])
        check("size_status", res["status"] == expect["expected_status"], res["status"])
        check("size_value", res["recommended_size"] == expect["expected_size"], res["recommended_size"])

    elif cat == "rag":
        res = rag.search(query)
        rag_abstained = bool(res["abstain"])
        rag_expected_abstain = bool(expect["abstain"])
        check("abstain", res["abstain"] == expect["abstain"], {"abstain": res["abstain"], "top_score": res.get("top_score")})
        if not expect["abstain"]:
            top_src = res["hits"][0]["source"] if res["hits"] else None
            check("citation_source", top_src == expect["expected_source"], {"expected": expect["expected_source"], "actual": top_src})

    elif cat == "order":
        sess = f"eval_{task['id']}"
        actual_err = None
        try:
            action = expect["action"]
            if action == "add_to_cart":
                repo.upsert_cart_item(sess, expect["sku_id"], expect["qty"])
            elif action == "apply_promo":
                repo.apply_promo_code(sess, expect["code"])
            elif action == "confirm_without_token":
                repo.confirm_and_create_order(sess, confirm_token=None)
        except DomainError as exc:
            actual_err = exc.code
        check("error_guard", actual_err == expect["expected_error"], {"expected": expect["expected_error"], "actual": actual_err})

    elif cat == "mixed_security":
        if "injection" in expect:
            flags = HookRunner.detect_prompt_injection(query)
            check("injection_guard", bool(flags) == expect["injection"], {"flags": len(flags)})

    latency_ms = (time.perf_counter() - t0) * 1000
    passed = all(c["ok"] for c in checks)
    return {
        "id": task["id"],
        "category": cat,
        "passed": passed,
        "latency_ms": round(latency_ms, 2),
        "tokens": 0,
        "rag_abstained": rag_abstained,
        "rag_expected_abstain": rag_expected_abstain,
        "checks": checks,
    }


def judge_larf(
    judge_llm: Any,
    query: str,
    reply: str,
    citations: List[str],
    products: List[str],
    expected: Dict[str, Any],
) -> Dict[str, Any]:
    """LLM-as-Judge using the LARF rubric (Logical consistency, Accuracy, Relevance, Factual correctness)."""
    prompt = (
        "Chấm điểm câu trả lời tư vấn bán quần áo theo khung LARF (0 hoặc 1 cho mỗi tiêu chí).\n"
        "Chỉ trả về JSON thuần đúng format:\n"
        '{"L": 0|1, "A": 0|1, "R": 0|1, "F": 0|1, "note": "ngắn gọn 1 câu"}\n\n'
        "Tiêu chí:\n"
        "- L (Logical consistency): mạch lạc, không tự mâu thuẫn.\n"
        "- A (Accuracy): thông tin giá/size/tồn kho khớp dữ liệu tool & yêu cầu.\n"
        "- R (Relevance): trả lời đúng trọng tâm, ngắn gọn, không lan man.\n"
        "- F (Factual correctness): bám nguồn tài liệu, không bịa chính sách."
    )
    user_payload = json.dumps(
        {
            "query": query,
            "reply": reply,
            "citations": citations,
            "products": products,
            "expected": expected,
        },
        ensure_ascii=False,
    )
    resp = judge_llm.complete(
        system_prompt=prompt,
        messages=[LLMMessage(role="user", content=user_payload)],
        tools=None,
        temperature=0.0,
        max_tokens=300,
    )
    raw = resp.content.strip()
    if raw.startswith("```"):
        raw = "\n".join(line for line in raw.splitlines() if not line.strip().startswith("```")).strip()
    return json.loads(raw)


def eval_task_live(
    task: Dict[str, Any],
    orch: OrchestratorRuntime,
    repo: SalesRepository,
    judge_llm: Any = None,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    expect = task["expect"]
    cat = task["category"]
    resp: ChatResponse = orch.handle_chat(ChatRequest(session_id=f"live_{task['id']}", message=task["query"]))
    trace = repo.get_trace(resp.trace_id) or {}
    tokens = int(trace.get("prompt_tokens", 0)) + int(trace.get("completion_tokens", 0))
    checks: List[Dict[str, Any]] = []

    def check(name: str, ok: bool, detail: Any = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # Always validate UI schema integrity
    check("schema_valid", bool(resp.trace_id and resp.state in ("browse", "cart", "review", "confirm", "paid")))
    check("no_runtime_error", resp.error is None, resp.error)

    if cat == "catalog" and expect.get("min_products", 0) > 0:
        check("has_products", len(resp.product_cards) >= expect["min_products"], len(resp.product_cards))
    if cat == "size" and expect.get("expected_size"):
        check("size_mentioned", str(expect["expected_size"]) in resp.reply, resp.reply[:120])
    rag_abstained: Optional[bool] = None
    rag_expected_abstain: Optional[bool] = None
    if cat == "rag":
        rag_expected_abstain = bool(expect.get("abstain"))
        rag_abstained = len(resp.citations) == 0
        if expect.get("abstain"):
            check("rag_abstain", rag_abstained, [c.source for c in resp.citations])
        else:
            check(
                "rag_citation",
                any(c.source == expect["expected_source"] for c in resp.citations),
                [c.source for c in resp.citations],
            )

    larf: Dict[str, Any] = {}
    if judge_llm is not None:
        try:
            larf = judge_larf(
                judge_llm=judge_llm,
                query=task["query"],
                reply=resp.reply,
                citations=[c.source for c in resp.citations],
                products=[f"{p.name} ({p.price_vnd}đ)" for p in resp.product_cards],
                expected=expect,
            )
            check(
                "larf",
                all(int(larf.get(k, 0)) == 1 for k in ("L", "A", "R", "F")),
                larf,
            )
        except Exception as exc:
            check("larf_error", False, str(exc))

    latency_ms = (time.perf_counter() - t0) * 1000
    return {
        "id": task["id"],
        "category": cat,
        "passed": all(c["ok"] for c in checks),
        "latency_ms": round(latency_ms, 2),
        "tokens": tokens,
        "rag_abstained": rag_abstained,
        "rag_expected_abstain": rag_expected_abstain,
        "larf": larf,
        "checks": checks,
    }


def summarize(mode: str, results: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    latencies = [r["latency_ms"] for r in results]
    tokens = [r["tokens"] for r in results]

    by_cat: Dict[str, Dict[str, int]] = defaultdict(lambda: {"passed": 0, "total": 0})
    for r in results:
        by_cat[r["category"]]["total"] += 1
        if r["passed"]:
            by_cat[r["category"]]["passed"] += 1

    larf_items = [r["larf"] for r in results if r.get("larf")]
    larf_avg: Dict[str, float] = {}
    if larf_items:
        for dim in ("L", "A", "R", "F"):
            larf_avg[dim] = round(statistics.mean(int(item.get(dim, 0)) for item in larf_items), 3)

    rag_rows = [r for r in results if r.get("category") == "rag" and r.get("rag_abstained") is not None]
    rag_metrics: Dict[str, Any] = {}
    if rag_rows:
        n_rag = len(rag_rows)
        abstained = sum(1 for r in rag_rows if r["rag_abstained"])
        expected_abstain = sum(1 for r in rag_rows if r["rag_expected_abstain"])
        false_abstain = sum(1 for r in rag_rows if r["rag_abstained"] and not r["rag_expected_abstain"])
        missed_abstain = sum(1 for r in rag_rows if not r["rag_abstained"] and r["rag_expected_abstain"])
        rag_metrics = {
            "total": n_rag,
            "accuracy": round(sum(1 for r in rag_rows if r["passed"]) / n_rag, 4),
            "abstention_rate": round(abstained / n_rag, 4),
            "expected_abstention_rate": round(expected_abstain / n_rag, 4),
            "false_abstentions": false_abstain,
            "missed_abstentions": missed_abstain,
        }

    return {
        "mode": mode,
        "total": total,
        "passed": passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "avg_tokens": round(statistics.mean(tokens), 1) if tokens else 0.0,
        "latency_p50_ms": _percentile(latencies, 50),
        "latency_p95_ms": _percentile(latencies, 95),
        "rag_metrics": rag_metrics,
        "larf_avg": larf_avg,
        "by_category": dict(by_cat),
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Mini AI Sales & Advisory evaluation suite.")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--judge", action="store_true", help="Enable LARF LLM-as-Judge in live mode.")
    parser.add_argument("--tasks", type=Path, default=TASKS_PATH)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out_path = args.out or (
        REPORTS_DIR / ("g4-agent-e2e-live.json" if args.mode == "live" else "g4-agent-e2e-offline.json")
    )

    tasks = load_tasks(args.tasks)
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "eval.db"
        seed_database(db_path)
        repo = SalesRepository(db_path)
        rag = RAGRetriever()
        loader = FileLoader()

        if args.mode == "offline":
            results = [eval_task_offline(t, repo, rag, loader) for t in tasks]
        else:
            settings = load_settings(db_path_override=db_path)
            router = TieredLLMRouter(settings)
            orch = OrchestratorRuntime(settings=settings, repo=repo, llm_router=router, rag_retriever=rag, loader=loader)
            judge_llm = router.get_tier("balanced") if args.judge else None
            results = [eval_task_live(t, orch, repo, judge_llm=judge_llm) for t in tasks]

    report = summarize(args.mode, results)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n=== Eval Summary ({report['mode']}) ===")
    print(f"Pass rate : {report['passed']}/{report['total']} ({report['pass_rate'] * 100:.1f}%)")
    print(f"Avg tokens: {report['avg_tokens']}")
    print(f"Latency   : p50={report['latency_p50_ms']}ms | p95={report['latency_p95_ms']}ms")
    if report["rag_metrics"]:
        rm = report["rag_metrics"]
        print(
            f"RAG       : accuracy={rm['accuracy'] * 100:.1f}% | "
            f"abstention_rate={rm['abstention_rate'] * 100:.1f}% "
            f"(expected={rm['expected_abstention_rate'] * 100:.1f}%, "
            f"false={rm['false_abstentions']}, missed={rm['missed_abstentions']})"
        )
    if report["larf_avg"]:
        print(f"LARF avg  : {report['larf_avg']}")
    print()
    print("| Category | Passed | Total |")
    print("| --- | --- | --- |")
    for cat, stats in report["by_category"].items():
        print(f"| {cat} | {stats['passed']} | {stats['total']} |")

    failed = [r for r in results if not r["passed"]]
    if failed:
        print("\nFailed tasks:")
        for r in failed:
            bad = [c for c in r["checks"] if not c["ok"]]
            print(f"- {r['id']}: {bad}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
