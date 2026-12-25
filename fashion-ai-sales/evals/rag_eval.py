#!/usr/bin/env python3
"""G9 RAG groundedness evaluation: recall@1, recall@3, MRR, abstention_rate, and metadata checks."""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.rag.retriever import RAGRetriever  # noqa: E402

TASKS_PATH = Path(__file__).resolve().parent / "rag-tasks.jsonl"
OUT_PATH = Path(__file__).resolve().parent / "rag-eval-results.json"


def main() -> int:
    rag = RAGRetriever()
    tasks = [json.loads(line) for line in TASKS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]

    recall_1_hits: List[int] = []
    recall_3_hits: List[int] = []
    mrr_scores: List[float] = []
    abstain_correct = 0
    abstained_count = 0
    expected_abstain_count = 0
    meta_complete = True
    details: List[Dict[str, Any]] = []

    for t in tasks:
        res = rag.search(t["query"], top_k=3)
        hits = res.get("hits") or []
        sources = [h["source"] for h in hits]
        if res["abstain"]:
            abstained_count += 1
        if t["abstain"]:
            expected_abstain_count += 1

        ok_abstain = bool(res["abstain"]) == bool(t["abstain"])
        if ok_abstain:
            abstain_correct += 1

        r1 = r3 = None
        rr = None
        if not t["abstain"]:
            r1 = 1 if (sources and sources[0] == t["expected_source"]) else 0
            r3 = 1 if t["expected_source"] in sources[:3] else 0
            rr = 0.0
            for idx, src in enumerate(sources[:3], start=1):
                if src == t["expected_source"]:
                    rr = round(1.0 / idx, 4)
                    break
            recall_1_hits.append(r1)
            recall_3_hits.append(r3)
            mrr_scores.append(rr)
            for h in hits:
                if not (h.get("chunk_id") and h.get("title") and h.get("updated_date")):
                    meta_complete = False

        details.append(
            {
                "id": t["id"],
                "expected_source": t["expected_source"],
                "expected_abstain": t["abstain"],
                "actual_abstain": res["abstain"],
                "sources": sources,
                "recall_at_1": r1,
                "recall_at_3": r3,
                "reciprocal_rank": rr,
                "passed": ok_abstain and (True if t["abstain"] else bool(r3)),
            }
        )

    total = len(tasks)
    passed = sum(1 for d in details if d["passed"])
    report = {
        "total": total,
        "passed": passed,
        "accuracy": round(passed / total, 4) if total else 0.0,
        "recall_at_1": round(statistics.mean(recall_1_hits), 4) if recall_1_hits else 0.0,
        "recall_at_3": round(statistics.mean(recall_3_hits), 4) if recall_3_hits else 0.0,
        "mrr": round(statistics.mean(mrr_scores), 4) if mrr_scores else 0.0,
        "abstention_rate": round(abstained_count / total, 4) if total else 0.0,
        "expected_abstention_rate": round(expected_abstain_count / total, 4) if total else 0.0,
        "abstain_accuracy": round(abstain_correct / total, 4) if total else 0.0,
        "chunk_metadata_complete": meta_complete,
        "details": details,
    }
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"RAG eval      : {passed}/{total} ({report['accuracy'] * 100:.1f}%) | "
        f"recall@1={report['recall_at_1'] * 100:.1f}% | recall@3={report['recall_at_3'] * 100:.1f}% | "
        f"MRR={report['mrr']:.3f}"
    )
    print(
        f"Abstention    : {report['abstention_rate'] * 100:.1f}% "
        f"(expected={report['expected_abstention_rate'] * 100:.1f}%, "
        f"abstain_acc={report['abstain_accuracy'] * 100:.1f}%)"
    )
    print(f"Chunk metadata: {'PASS' if meta_complete else 'FAIL'} (chunk_id + title + updated_date)")
    return 0 if (passed == total and meta_complete) else 1


if __name__ == "__main__":
    raise SystemExit(main())
