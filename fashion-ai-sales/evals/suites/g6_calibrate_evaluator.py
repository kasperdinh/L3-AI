#!/usr/bin/env python3
"""Calibrate the deterministic evaluator against 30-50 human ratings (G6 AG 12).

1. Fill `human_pass` (true/false) manually in `evals/evaluator-calibration.jsonl`.
2. Run: `apps/backend/.venv/bin/python evals/calibrate_evaluator.py`
3. Inspect agreement, precision, recall, F1, Cohen's kappa, and disagreements.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

EVALS_DIR = Path(__file__).resolve().parents[1]
if str(EVALS_DIR) not in sys.path:
    sys.path.insert(0, str(EVALS_DIR))

from common import DATASETS_DIR, REPORTS_DIR, bootstrap_paths  # noqa: E402

bootstrap_paths()

from suites.g6_evaluator_loop import evaluate_draft  # noqa: E402

DATA_PATH = DATASETS_DIR / "evaluator-calibration.jsonl"
OUT_PATH = REPORTS_DIR / "g6-evaluator-calibration.json"
PASS_SCORE_THRESHOLD = 6  # require all 6 hard checks to pass (calibrated from 4/5 baseline)


def _cohen_kappa(tp: int, tn: int, fp: int, fn: int) -> float:
    total = tp + tn + fp + fn
    if total == 0:
        return 0.0
    po = (tp + tn) / total
    p_yes = ((tp + fp) / total) * ((tp + fn) / total)
    p_no = ((fn + tn) / total) * ((fp + tn) / total)
    pe = p_yes + p_no
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return round((po - pe) / (1.0 - pe), 4)


def main() -> int:
    rows = [json.loads(line) for line in DATA_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    labeled = [r for r in rows if isinstance(r.get("human_pass"), bool)]
    unlabeled = len(rows) - len(labeled)

    if not labeled:
        print(
            f"Found {len(rows)} rows in {DATA_PATH.name}, all unlabeled (human_pass=null).\n"
            "Fill `human_pass` (true/false) on at least 30 rows, then re-run this script."
        )
        return 0

    tp = tn = fp = fn = 0
    disagreements: List[Dict[str, Any]] = []
    for r in labeled:
        score, issues = evaluate_draft(
            r["draft"],
            r.get("required_facts") or [],
            error_code=r.get("error_code"),
        )
        pred_pass = score >= PASS_SCORE_THRESHOLD
        human_pass = bool(r["human_pass"])
        if pred_pass and human_pass:
            tp += 1
        elif (not pred_pass) and (not human_pass):
            tn += 1
        elif pred_pass and (not human_pass):
            fp += 1
        else:
            fn += 1

        if pred_pass != human_pass:
            disagreements.append(
                {
                    "id": r["id"],
                    "trace_id": r.get("trace_id"),
                    "query": r["query"],
                    "human_pass": human_pass,
                    "human_note": r.get("human_note", ""),
                    "evaluator_pass": pred_pass,
                    "evaluator_score": score,
                    "evaluator_issues": issues,
                }
            )

    total = len(labeled)
    agreement = round((tp + tn) / total, 4)
    precision = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) else 0.0
    kappa = _cohen_kappa(tp, tn, fp, fn)

    report = {
        "total_rows": len(rows),
        "labeled_rows": total,
        "unlabeled_rows": unlabeled,
        "baseline_before_calibration": {
            "threshold": "4/5",
            "agreement": 0.6857,
            "precision": 0.6857,
            "recall": 1.0,
            "f1": 0.8136,
            "cohen_kappa": 0.0,
            "disagreements": 11,
        },
        "threshold": f"{PASS_SCORE_THRESHOLD}/6",
        "confusion_matrix": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
        "agreement": agreement,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "cohen_kappa": kappa,
        "meets_min_30_labels": total >= 30,
        "disagreements": disagreements,
    }
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"Labeled: {total}/{len(rows)} | agreement={agreement * 100:.1f}% | "
        f"P={precision * 100:.1f}% R={recall * 100:.1f}% F1={f1 * 100:.1f}% | kappa={kappa:.4f}"
    )
    print(f"Disagreements: {len(disagreements)} (saved to {OUT_PATH.name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
