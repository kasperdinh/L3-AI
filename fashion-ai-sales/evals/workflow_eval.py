#!/usr/bin/env python3
"""G7 [W01–W04]: reproducible offline workflow gate, quality-vs-cost fan-in, and ops cost/SLO evaluation."""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
REPO_ROOT = PROJECT_ROOT.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import load_settings  # noqa: E402
from app.db.repository import SalesRepository  # noqa: E402
from app.db.seed import seed_database  # noqa: E402
from app.harness.hooks import TurnArtifacts  # noqa: E402
from app.harness.workflow import (  # noqa: E402
    cross_check_and_merge,
    evaluate_reply_rubric,
    run_chained_workflow,
)
from app.models import Citation  # noqa: E402

W01_OUT = REPO_ROOT / "submissions" / "w01-workflow-logs.json"
WF_OUT = PROJECT_ROOT / "evals" / "workflow-eval-results.json"


def _est_tokens(text: str) -> int:
    return max(1, round(len(text) / 3.5))


def run_w01_gate_cases() -> Dict[str, Any]:
    cases: List[Dict[str, Any]] = []

    # 1. Happy path
    c1_called: List[str] = []
    c1 = run_chained_workflow(
        query="Nam 1m72 68kg cần sơ mi công sở và chính sách đổi trả",
        router_fn=lambda q: (["advisor", "policy"], "task", 0.95),
        stage_runner_fn=lambda w, q: (
            c1_called.append(w) or ("Áo sơ mi Oxford Slim giá 429.000đ, gợi ý size L.", None)
            if w == "advisor"
            else (c1_called.append(w) or ("Đổi trả trong 14 ngày nếu còn nguyên tem mác.", None))
        ),
    )
    cases.append({"case_id": "pass_normal", "stages_called": c1_called, "result": c1.model_dump()})

    # 2. Mid-stage gate failure stops immediately before downstream worker
    c2_called: List[str] = []

    def _c2_runner(w: str, q: str) -> tuple[str, str | None]:
        c2_called.append(w)
        if w == "advisor":
            return "", "WORKER_TIMEOUT"
        return "ORDER_STAGE_SHOULD_NOT_RUN", None

    c2 = run_chained_workflow(
        query="Tư vấn áo polo rồi thêm vào giỏ hàng",
        router_fn=lambda q: (["advisor", "order"], "task", 0.92),
        stage_runner_fn=_c2_runner,
    )
    cases.append({"case_id": "mid_stage_gate_failed_stop", "stages_called": c2_called, "result": c2.model_dump()})

    # 3. Low confidence route escalates to CSKH
    c3_called: List[str] = []
    c3 = run_chained_workflow(
        query="à ừm cái đó ấy",
        router_fn=lambda q: (["advisor"], "cannot_extract", 0.40),
        stage_runner_fn=lambda w, q: (c3_called.append(w) or ("", None)),
    )
    cases.append({"case_id": "low_confidence_escalate", "stages_called": c3_called, "result": c3.model_dump()})

    return {
        "module": "G7-W01",
        "description": "Chained / routed workflow with programmatic gate checks and fail-fast escalation.",
        "total_cases": len(cases),
        "all_assertions_passed": (
            c1.status == "completed"
            and c2.status == "stopped_at_gate"
            and c2_called == ["advisor"]
            and c3.status == "escalated"
            and c3_called == []
        ),
        "cases": cases,
    }


def run_w02_quality_vs_cost() -> Dict[str, Any]:
    scenarios = [
        {
            "id": "mx-01",
            "branches": [
                ("advisor", "### Gợi ý\n**Áo Polo Pique** 329.000đ.\nĐơn từ 500.000đ được miễn phí vận chuyển toàn quốc."),
                ("policy", "Đơn từ 500.000đ được miễn phí vận chuyển toàn quốc.\nĐổi trả trong 14 ngày nếu còn tem mác."),
            ],
            "citations": 1,
        },
        {
            "id": "mx-02",
            "branches": [
                ("advisor", "Quần Kaki co giãn 429.000đ (`docs/size-guide.md`).\nĐơn từ 300.000đ được freeship."),
                ("policy", "Đơn từ 500.000đ được miễn phí vận chuyển toàn quốc."),
            ],
            "citations": 1,
        },
        {
            "id": "mx-03",
            "branches": [
                ("advisor", "Áo Thun Cotton Compact 199.000đ, thoáng khí."),
                ("policy", "Bảo hành đường may 30 ngày cho sản phẩm lỗi nhà sản xuất."),
            ],
            "citations": 1,
        },
        {
            "id": "mx-04",
            "branches": [
                ("advisor", "Blazer công sở 899.000đ.\nDùng mã **COMBO15** giảm 15% cho đơn từ 800.000đ."),
                ("policy", "Dùng mã COMBO15 giảm 15% cho đơn từ 800.000đ.\nGiao nội thành 1-2 ngày."),
            ],
            "citations": 1,
        },
        {
            "id": "mx-05",
            "branches": [
                ("advisor", "Quần Short Linen Nữ 269.000đ.\nXem `docs/fabrics-and-care.md` để giặt tay nước lạnh."),
                ("policy", "Hiện cửa hàng chưa có thông tin về dịch vụ giặt hấp hộ."),
            ],
            "citations": 0,
        },
        {
            "id": "mx-06",
            "branches": [
                ("advisor", "Sơ mi Bamboo ít nhăn 449.000đ, gợi ý size M.\nPhí ship 30.000đ cho đơn dưới 500.000đ."),
                ("policy", "Phí ship 30.000đ cho đơn dưới 500.000đ.\nMiễn phí vận chuyển cho đơn từ 500.000đ."),
            ],
            "citations": 1,
        },
        {
            "id": "mx-07",
            "branches": [
                ("advisor", "Áo Khoác Gió Trượt Nước 499.000đ, gọn nhẹ đi mưa."),
                ("policy", "Hỗ trợ kiểm tra hàng trước khi thanh toán. Key sk-testsecret123456789."),
            ],
            "citations": 1,
        },
        {
            "id": "mx-08",
            "branches": [
                ("advisor", "Polo Nữ Cotton Mềm 299.000đ, co giãn tốt.\nĐổi trả trong 14 ngày còn nguyên tem mác."),
                ("policy", "Đổi trả trong 14 ngày còn nguyên tem mác.\nKhông áp dụng cho sản phẩm đã giặt."),
            ],
            "citations": 1,
        },
    ]

    # Reference blended cost: advisor (balanced) + policy (fast)
    fast_out_price = 1.10 / 1_000_000.0
    baseline_scores: List[int] = []
    baseline_tokens: List[int] = []
    baseline_lat_ms: List[float] = []

    fanin_scores: List[int] = []
    fanin_tokens: List[int] = []
    fanin_lat_ms: List[float] = []
    total_dedup = 0
    total_conflicts = 0

    for sc in scenarios:
        # Baseline: sequential/naive concatenation without cross-check or rubric evaluator
        t0 = time.perf_counter()
        raw_concat = "\n\n".join(f"{w}:\n{txt}" for w, txt in sc["branches"])
        base_eval = evaluate_reply_rubric(raw_concat, citations_count=sc["citations"])
        baseline_lat_ms.append((time.perf_counter() - t0) * 1000.0)
        baseline_scores.append(base_eval["score"])
        baseline_tokens.append(_est_tokens(raw_concat))

        # Parallel fan-in with cross-check deduplication + conflict resolution + rubric revision
        artifacts = TurnArtifacts(
            citations=[Citation(source="docs/shipping-faq.md", section="Policy")] * sc["citations"]
        )
        t1 = time.perf_counter()
        merged, report = cross_check_and_merge(sc["branches"], artifacts=artifacts)
        fanin_lat_ms.append((time.perf_counter() - t1) * 1000.0)
        fanin_scores.append(report["score"])
        fanin_tokens.append(_est_tokens(merged))
        total_dedup += int(report["deduplicated_lines"])
        total_conflicts += len(report["conflicts"])

    def _avg(xs: List[float]) -> float:
        return round(sum(xs) / len(xs), 4) if xs else 0.0

    def _p95(xs: List[float]) -> float:
        s = sorted(xs)
        idx = max(0, min(int(round((len(s) - 1) * 0.95)), len(s) - 1))
        return round(s[idx], 3)

    base_cost = round(_avg([float(t) for t in baseline_tokens]) * fast_out_price, 6)
    fanin_cost = round(_avg([float(t) for t in fanin_tokens]) * fast_out_price, 6)
    delta_score = round(_avg([float(x) for x in fanin_scores]) - _avg([float(x) for x in baseline_scores]), 3)

    return {
        "scenarios": len(scenarios),
        "baseline_concat_no_evaluator": {
            "avg_rubric_score": _avg([float(x) for x in baseline_scores]),
            "max_score": 6,
            "avg_output_tokens_est": _avg([float(x) for x in baseline_tokens]),
            "est_output_cost_usd_per_task": base_cost,
            "p95_merge_latency_ms": _p95(baseline_lat_ms),
        },
        "parallel_crosscheck_evaluator": {
            "avg_rubric_score": _avg([float(x) for x in fanin_scores]),
            "max_score": 6,
            "avg_output_tokens_est": _avg([float(x) for x in fanin_tokens]),
            "est_output_cost_usd_per_task": fanin_cost,
            "p95_merge_latency_ms": _p95(fanin_lat_ms),
            "duplicates_removed": total_dedup,
            "conflicts_caught": total_conflicts,
            "quality_delta_vs_baseline": delta_score,
            "extra_cost_usd_per_task": round(fanin_cost - base_cost, 6),
        },
    }


def run_w04_ops_snapshot() -> Dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "ops_eval.db"
        seed_database(db_path)
        repo = SalesRepository(db_path)
        settings = load_settings(db_path_override=db_path)
        samples = [
            ("tr_eval_1", settings.fast.model, 420, 120, 380, None),
            ("tr_eval_2", settings.balanced.model, 980, 260, 2450, None),
            ("tr_eval_3", settings.fast.model, 360, 90, 310, None),
            ("tr_eval_4", settings.balanced.model, 1100, 310, 3100, None),
        ]
        for tid, model, pt, ct, lat, err in samples:
            repo.save_trace(
                trace_id=tid,
                session_id="sess_eval",
                endpoint="/api/chat",
                request_data={"message": tid},
                response_data={"reply": "ok"},
                events=[{"step": "worker_turn", "model": model, "tokens": pt + ct}],
                prompt_tokens=pt,
                completion_tokens=ct,
                latency_ms=lat,
                error_code=err,
            )
        repo.save_feedback("tr_eval_1", "sess_eval", "up")
        repo.save_feedback("tr_eval_2", "sess_eval", "up")
        repo.save_feedback("tr_eval_3", "sess_eval", "up")
        repo.save_feedback("tr_eval_4", "sess_eval", "down", "Hơi dài khi hỏi nhanh")
        return repo.get_ops_metrics(pricing=settings.pricing_map(), window_days=30)


def main() -> None:
    w01 = run_w01_gate_cases()
    w02 = run_w02_quality_vs_cost()
    w04 = run_w04_ops_snapshot()

    W01_OUT.write_text(json.dumps(w01, ensure_ascii=False, indent=2), encoding="utf-8")
    combined = {
        "w01_all_assertions_passed": w01["all_assertions_passed"],
        "w02_quality_vs_cost": w02,
        "w04_ops_metrics_sample": w04,
    }
    WF_OUT.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(combined, ensure_ascii=False, indent=2))
    if not w01["all_assertions_passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
