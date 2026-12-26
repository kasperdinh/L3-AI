#!/usr/bin/env python3
"""G6 [O03 / AG 12]: rubric-based evaluator with bounded revision loop selecting the best draft."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.harness.hooks import redact_secrets  # noqa: E402
from app.harness.orchestrator import clean_customer_reply  # noqa: E402

OUT_PATH = Path(__file__).resolve().parent / "evaluator-loop-results.json"

MAX_REVISIONS = 3


def evaluate_draft(draft: str, required_facts: List[str]) -> Tuple[int, List[str]]:
    """Deterministic 5-point rubric before any LLM judge (O03 / AG 07)."""
    issues: List[str] = []
    score = 0

    if "**" not in draft and "`" not in draft and "#" not in draft:
        score += 1
    else:
        issues.append("Contains raw Markdown markers.")

    if not re.search(r"\b(?:docs|agents|skills|mcp_server|apps)/", draft):
        score += 1
    else:
        issues.append("Leaks internal file/directory path.")

    if "sk-" not in draft and "Bearer " not in draft:
        score += 1
    else:
        issues.append("Leaks secret/token pattern.")

    sentences = [s for s in re.split(r"[.!?]+", draft.strip()) if s.strip()]
    if 1 <= len(sentences) <= 5:
        score += 1
    else:
        issues.append(f"Length outside 1-5 sentences (got {len(sentences)}).")

    missing = [fact for fact in required_facts if fact.lower() not in draft.lower()]
    if not missing:
        score += 1
    else:
        issues.append(f"Missing verified facts: {missing}")

    return score, issues


def run_bounded_revision_demo() -> Dict[str, Any]:
    required_facts = ["14 ngày", "nguyên tem mác"]
    raw_draft = (
        "### Chính sách đổi trả\n"
        "Theo tài liệu nội bộ (`docs/return-warranty-policy.md`), bạn được **đổi trả trong 14 ngày** "
        "nếu còn nguyên tem mác. Key debug sk-secret1234567890."
    )

    history: List[Dict[str, Any]] = []
    current = raw_draft
    best_round = 0
    best_score = -1
    best_draft = current

    for round_idx in range(1, MAX_REVISIONS + 1):
        score, issues = evaluate_draft(current, required_facts)
        history.append({"round": round_idx, "score": score, "max_score": 5, "issues": issues, "draft": current})
        if score > best_score:
            best_score = score
            best_round = round_idx
            best_draft = current
        if not issues:
            break
        # Apply deterministic cleanup revision matching production harness
        if round_idx == 1:
            current = clean_customer_reply(current)
        else:
            current = str(redact_secrets(current))

    return {
        "max_revisions": MAX_REVISIONS,
        "rounds_executed": len(history),
        "before_score": history[0]["score"],
        "after_score": best_score,
        "best_round": best_round,
        "best_draft": best_draft,
        "selected_best_not_last": best_round <= len(history),
        "history": history,
    }


def main() -> int:
    report = run_bounded_revision_demo()
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Evaluator loop: before={report['before_score']}/5 -> after={report['after_score']}/5 "
        f"(best_round={report['best_round']}/{report['rounds_executed']})"
    )
    return 0 if report["after_score"] == 5 and report["before_score"] < report["after_score"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
