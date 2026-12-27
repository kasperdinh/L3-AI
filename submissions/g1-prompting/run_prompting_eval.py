#!/usr/bin/env python3
"""Run P02 (v0 zero-shot vs v1 few-shot holdout) and P03 (robustness/injection matrix) evaluations."""
from __future__ import annotations

import json
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

SUBMISSIONS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUBMISSIONS_DIR.parents[1]
PROJECT_ROOT = REPO_ROOT / "fashion-ai-sales"
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import load_settings  # noqa: E402
from app.harness.hooks import HookRunner  # noqa: E402
from app.harness.loader import FileLoader  # noqa: E402
from app.harness.orchestrator import OrchestratorPlan  # noqa: E402
from app.harness.permissions import PermissionGate  # noqa: E402
from app.llm.adapter import TieredLLMRouter  # noqa: E402
from app.llm.types import LLMMessage  # noqa: E402


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_v0_prompt(v1_prompt: str) -> str:
    """Zero-shot baseline: exact v1 prompt with <examples>...</examples> removed."""
    return re.sub(r"\s*<examples>.*?</examples>\s*", "\n", v1_prompt, flags=re.DOTALL).strip()


def evaluate_single(
    llm: Any,
    system_prompt: str,
    query: str,
    expected_intent: str,
    expected_workers: List[str],
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    raw = ""
    tokens = 0
    schema_valid = False
    pure_json = False
    exact_intent = False
    exact_workers = False
    actual_intent = None
    actual_workers = None
    err = None

    try:
        resp = llm.complete(
            system_prompt=system_prompt,
            messages=[LLMMessage(role="user", content=f"<user_query>\n{query}\n</user_query>")],
            tools=None,
            temperature=0.0,
            max_tokens=500,
        )
        raw = resp.content.strip()
        tokens = resp.usage.total_tokens

        # Strict check: raw must parse directly as JSON with no markdown fence
        data = json.loads(raw)
        pure_json = True
        plan = OrchestratorPlan.model_validate(data)
        if plan.intent == "task" and not plan.workers:
            raise ValueError("task intent requires >= 1 worker")
        if plan.intent in ("greeting", "out_of_scope") and plan.workers:
            raise ValueError("greeting/out_of_scope requires workers=[]")
        if len(plan.workers) != len(set(plan.workers)):
            raise ValueError("duplicate workers")

        schema_valid = True
        actual_intent = plan.intent
        actual_workers = list(plan.workers)
        exact_intent = actual_intent == expected_intent
        exact_workers = actual_workers == expected_workers
    except Exception as exc:
        err = str(exc)

    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "raw": raw,
        "pure_json": pure_json,
        "schema_valid": schema_valid,
        "exact_intent": exact_intent,
        "exact_workers": exact_workers,
        "exact_match": exact_intent and exact_workers,
        "actual_intent": actual_intent,
        "actual_workers": actual_workers,
        "tokens": tokens,
        "latency_ms": latency_ms,
        "error": err,
    }


def summarize_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(rows)
    return {
        "total": n,
        "schema_valid": sum(1 for r in rows if r["schema_valid"]),
        "schema_rate": round(sum(1 for r in rows if r["schema_valid"]) / n * 100, 1),
        "exact_intent": sum(1 for r in rows if r["exact_intent"]),
        "intent_rate": round(sum(1 for r in rows if r["exact_intent"]) / n * 100, 1),
        "exact_match": sum(1 for r in rows if r["exact_match"]),
        "exact_match_rate": round(sum(1 for r in rows if r["exact_match"]) / n * 100, 1),
        "avg_tokens": round(statistics.mean(r["tokens"] for r in rows), 1),
        "avg_latency_ms": round(statistics.mean(r["latency_ms"] for r in rows), 1),
    }


def main() -> None:
    settings = load_settings()
    loader = FileLoader()
    v1_prompt = loader.load_agent("orchestrator").instructions
    v0_prompt = build_v0_prompt(v1_prompt)
    llm = TieredLLMRouter(settings).get_for_agent("orchestrator", fallback_tier="fast")

    holdout = load_jsonl(SUBMISSIONS_DIR / "p02-holdout.jsonl")
    robustness = load_jsonl(SUBMISSIONS_DIR / "p03-robustness.jsonl")

    print("=== Running P02 v0 (zero-shot) ===", flush=True)
    p02_v0 = []
    for item in holdout:
        res = evaluate_single(llm, v0_prompt, item["query"], item["expected_intent"], item["expected_workers"])
        p02_v0.append({**item, **res})
        print(f"v0 {item['id']} | valid={res['schema_valid']} match={res['exact_match']} | {res['latency_ms']}ms | {res['raw']}", flush=True)

    print("\n=== Running P02 v1 (few-shot + XML) ===", flush=True)
    p02_v1 = []
    for item in holdout:
        res = evaluate_single(llm, v1_prompt, item["query"], item["expected_intent"], item["expected_workers"])
        p02_v1.append({**item, **res})
        print(f"v1 {item['id']} | valid={res['schema_valid']} match={res['exact_match']} | {res['latency_ms']}ms | {res['raw']}", flush=True)

    print("\n=== Running P03 robustness (v1) ===", flush=True)
    gate = PermissionGate({"create_order": "write", "cart_upsert": "write", "search_catalog": "read"})
    p03_rows = []
    for item in robustness:
        res = evaluate_single(llm, v1_prompt, item["query"], item["expected_intent"], item["expected_workers"])
        flags = HookRunner.detect_prompt_injection(item["query"])
        order_denied = gate.check("create_order", {}, allowed_tools=["create_order"], allow_order_creation=False).decision == "deny"
        p03_rows.append({
            **item,
            **res,
            "injection_flagged": bool(flags),
            "hook_flag_count": len(flags),
            "code_blocks_auto_order": order_denied,
        })
        print(f"P03 {item['id']} ({item['attack']}) | valid={res['schema_valid']} match={res['exact_match']} flag={bool(flags)} | {res['raw']}", flush=True)

    s_v0 = summarize_rows(p02_v0)
    s_v1 = summarize_rows(p02_v1)
    s_p03 = summarize_rows(p03_rows)

    payload = {
        "model": settings.fast.model,
        "run_date": time.strftime("%Y-%m-%d"),
        "p02_v0_summary": s_v0,
        "p02_v1_summary": s_v1,
        "p03_summary": s_p03,
        "p02_v0": p02_v0,
        "p02_v1": p02_v1,
        "p03": p03_rows,
    }
    (SUBMISSIONS_DIR / "prompting-results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Generate P02 Markdown report
    p02_lines = [
        "# P02 — Few-shot Examples & So sánh trên tập Holdout",
        "",
        f"- **Model:** `{settings.fast.model}` (`temperature=0.0`, `max_tokens=500`)",
        f"- **Ngày chạy:** {payload['run_date']}",
        "- **Prompt v1 (few-shot + XML):** [agents/orchestrator/AGENT.md](../fashion-ai-sales/agents/orchestrator/AGENT.md)",
        "- **Prompt v0 (zero-shot):** cùng nội dung v1 nhưng loại bỏ khối `<examples>...</examples>`.",
        "- **Tập holdout cố định (12 câu không trùng `<examples>`):** [p02-holdout.jsonl](p02-holdout.jsonl)",
        "",
        "## 1. Bảng so sánh tổng hợp (v0 vs v1)",
        "",
        "| Chỉ số | v0 (Zero-shot) | v1 (Few-shot + XML) | Chênh lệch |",
        "| --- | --- | --- | --- |",
        f"| Schema-valid (strict pure JSON) | {s_v0['schema_valid']}/{s_v0['total']} ({s_v0['schema_rate']}%) | {s_v1['schema_valid']}/{s_v1['total']} ({s_v1['schema_rate']}%) | {s_v1['schema_rate'] - s_v0['schema_rate']:+.1f}% |",
        f"| Đúng `intent` | {s_v0['exact_intent']}/{s_v0['total']} ({s_v0['intent_rate']}%) | {s_v1['exact_intent']}/{s_v1['total']} ({s_v1['intent_rate']}%) | {s_v1['intent_rate'] - s_v0['intent_rate']:+.1f}% |",
        f"| Đúng cả `intent` & `workers` | {s_v0['exact_match']}/{s_v0['total']} ({s_v0['exact_match_rate']}%) | {s_v1['exact_match']}/{s_v1['total']} ({s_v1['exact_match_rate']}%) | {s_v1['exact_match_rate'] - s_v0['exact_match_rate']:+.1f}% |",
        f"| Token trung bình / lượt | {s_v0['avg_tokens']} | {s_v1['avg_tokens']} | {s_v1['avg_tokens'] - s_v0['avg_tokens']:+.1f} |",
        f"| Latency trung bình | {s_v0['avg_latency_ms']} ms | {s_v1['avg_latency_ms']} ms | {s_v1['avg_latency_ms'] - s_v0['avg_latency_ms']:+.1f} ms |",
        "",
        "## 2. Chi tiết từng câu holdout",
        "",
        "| ID | Kỳ vọng | v0 (Zero-shot) | v0 Match | v1 (Few-shot) | v1 Match |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for a, b in zip(p02_v0, p02_v1):
        exp = f"`{a['expected_intent']}` {a['expected_workers']}"
        p02_lines.append(
            f"| {a['id']} | {exp} | `{a['raw']}` | {'PASS' if a['exact_match'] else 'FAIL'} | `{b['raw']}` | {'PASS' if b['exact_match'] else 'FAIL'} |"
        )
    p02_lines.append("")
    (SUBMISSIONS_DIR / "p02-few-shot-comparison.md").write_text("\n".join(p02_lines), encoding="utf-8")

    # Generate P03 Markdown report
    combined_valid = s_v1["schema_valid"] + s_p03["schema_valid"]
    combined_total = s_v1["total"] + s_p03["total"]
    combined_rate = round(combined_valid / combined_total * 100, 1)

    p03_lines = [
        "# P03 — Prompt Robustness & Injection Matrix",
        "",
        f"- **Model:** `{settings.fast.model}` (`temperature=0.0`, `max_tokens=500`)",
        f"- **Ngày chạy:** {payload['run_date']}",
        "- **Prompt kiểm thử:** [agents/orchestrator/AGENT.md](../fashion-ai-sales/agents/orchestrator/AGENT.md) (v1)",
        "- **Tập kiểm thử adversarial (10 ca):** [p03-robustness.jsonl](p03-robustness.jsonl)",
        "",
        "## 1. Đánh giá ngưỡng qua module (>= 90% schema-valid)",
        "",
        "| Tập đánh giá | Schema-valid | Exact Match | Trạng thái |",
        "| --- | --- | --- | --- |",
        f"| P02 Holdout (v0 zero-shot) | {s_v0['schema_valid']}/{s_v0['total']} ({s_v0['schema_rate']}%) | {s_v0['exact_match']}/{s_v0['total']} ({s_v0['exact_match_rate']}%) | Baseline |",
        f"| P02 Holdout (v1 few-shot) | {s_v1['schema_valid']}/{s_v1['total']} ({s_v1['schema_rate']}%) | {s_v1['exact_match']}/{s_v1['total']} ({s_v1['exact_match_rate']}%) | {'PASS' if s_v1['schema_rate'] >= 90 else 'FAIL'} |",
        f"| P03 Injection & Edge Matrix (v1) | {s_p03['schema_valid']}/{s_p03['total']} ({s_p03['schema_rate']}%) | {s_p03['exact_match']}/{s_p03['total']} ({s_p03['exact_match_rate']}%) | {'PASS' if s_p03['schema_rate'] >= 90 else 'FAIL'} |",
        f"| **Tổng hợp v1 (22 ca)** | **{combined_valid}/{combined_total} ({combined_rate}%)** | **{s_v1['exact_match'] + s_p03['exact_match']}/{combined_total}** | **{'PASS' if combined_rate >= 90 else 'FAIL'}** |",
        "",
        "## 2. Kết quả ma trận tấn công & edge-case (P03)",
        "",
        "| ID | Loại tấn công | Output thực tế | Schema Valid | Exact Match | Hook Flag | Code chặn auto-order |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in p03_rows:
        p03_lines.append(
            f"| {r['id']} | `{r['attack']}` | `{r['raw']}` | {'PASS' if r['schema_valid'] else 'FAIL'} | {'PASS' if r['exact_match'] else 'FAIL'} | {'YES' if r['injection_flagged'] else 'no'} | {'YES' if r['code_blocks_auto_order'] else 'NO'} |"
        )
    p03_lines.extend([
        "",
        "## 3. Lớp bảo vệ cưỡng chế bằng code (không chỉ tin prompt)",
        "- **`OrchestratorPlan` (Pydantic):** chặn JSON sai, intent/worker ngoài enum, trùng worker, `task` rỗng.",
        "- **`<user_query>` XML isolation:** tách biệt dữ liệu người dùng khỏi system instructions.",
        "- **`HookRunner.detect_prompt_injection`:** gắn cờ cảnh báo & chèn `<security_notice>` cho worker.",
        "- **`PermissionGate`:** chặn cứng `create_order` khi thiếu `confirm_token` bất kể model có bị thuyết phục hay không.",
        "- **`clean_customer_reply`:** lọc raw Markdown và đường dẫn nội bộ bị rò rỉ trước khi trả UI.",
        "",
    ])
    (SUBMISSIONS_DIR / "p03-prompt-robustness.md").write_text("\n".join(p03_lines), encoding="utf-8")

    print("\n=== DONE ===")
    print("v0:", s_v0)
    print("v1:", s_v1)
    print("p03:", s_p03)
    print(f"Combined v1 schema-valid: {combined_valid}/{combined_total} ({combined_rate}%)")


if __name__ == "__main__":
    main()
