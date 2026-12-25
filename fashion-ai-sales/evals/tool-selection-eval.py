#!/usr/bin/env python3
"""G3 live LLM tool-selection accuracy eval on a labelled set (tool_choice='auto')."""
from __future__ import annotations

import json
import sys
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
from app.harness.orchestrator import POLICY_DOCS_TOOL_SPEC  # noqa: E402
from app.llm.adapter import TieredLLMRouter  # noqa: E402
from app.llm.types import LLMMessage, ToolSpec  # noqa: E402
from mcp_server.schemas import MCP_TOOLS  # noqa: E402

OUT_PATH = Path(__file__).resolve().parent / "tool-selection-results.json"

LABELED_QUERIES: List[Dict[str, Any]] = [
    {"id": "ts-01", "query": "Tìm áo sơ mi trắng công sở dưới 500k", "expected_any": ["search_catalog"]},
    {"id": "ts-02", "query": "Cho mình xem chi tiết sản phẩm mã shirt-bamboo-01", "expected_any": ["get_product_detail"]},
    {"id": "ts-03", "query": "Kiểm tra tồn kho SKU shirt-oxford-02-L-WHT", "expected_any": ["check_sku_stock"]},
    {"id": "ts-04", "query": "Nam 1m72 68kg mặc áo sơ mi regular fit size nào?", "expected_any": ["recommend_size"]},
    {"id": "ts-05", "query": "Xem giúp mình giỏ hàng hiện tại", "expected_any": ["get_cart"]},
    {"id": "ts-06", "query": "Tra cứu trạng thái đơn hàng ORD-20261223-3ED72A", "expected_any": ["lookup_order"]},
    {"id": "ts-07", "query": "Cửa hàng đang có những mã giảm giá nào?", "expected_any": ["get_promos"]},
    {"id": "ts-08", "query": "Chính sách đổi trả trong bao nhiêu ngày?", "expected_any": ["search_policy_docs"]},
    {"id": "ts-09", "query": "Áp dụng mã WELCOME10 vào giỏ hàng giúp mình", "expected_any": ["apply_promo", "get_cart"]},
    {"id": "ts-10", "query": "Xin chào shop nhé", "expected_any": []},
]


def build_tool_specs() -> List[ToolSpec]:
    specs = [
        ToolSpec(name=t["name"], description=t["description"], parameters=t["inputSchema"], permission=t["permission"])
        for t in MCP_TOOLS
        if t["name"] != "create_order"
    ]
    specs.append(POLICY_DOCS_TOOL_SPEC)
    return specs


def main() -> int:
    settings = load_settings()
    llm = TieredLLMRouter(settings).get_for_agent("orchestrator", fallback_tier="fast")
    tools = build_tool_specs()
    sys_prompt = (
        "Bạn là trợ lý bán quần áo. Chọn tool phù hợp nhất để xử lý câu hỏi người dùng "
        "(chỉ gọi tool khi cần tra cứu hoặc thao tác dữ liệu; không gọi tool với lời chào xã giao)."
    )

    rows: List[Dict[str, Any]] = []
    for item in LABELED_QUERIES:
        t0 = time.perf_counter()
        resp = llm.complete(
            system_prompt=sys_prompt,
            messages=[LLMMessage(role="user", content=item["query"])],
            tools=tools,
            temperature=0.0,
            max_tokens=300,
            tool_choice="auto",
        )
        ms = int((time.perf_counter() - t0) * 1000)
        called = [tc.name for tc in resp.tool_calls]
        exp = item["expected_any"]
        ok = (called == []) if not exp else any(name in called for name in exp)
        rows.append(
            {
                "id": item["id"],
                "query": item["query"],
                "expected_any": exp,
                "called_tools": called,
                "latency_ms": ms,
                "passed": ok,
            }
        )
        print(f"{item['id']} | ok={ok} | exp={exp} | called={called} | {ms}ms", flush=True)

    passed = sum(1 for r in rows if r["passed"])
    total = len(rows)
    report = {
        "model": settings.fast.model,
        "tool_choice": "auto",
        "total": total,
        "passed": passed,
        "accuracy": round(passed / total, 4) if total else 0.0,
        "results": rows,
    }
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Tool-selection accuracy: {passed}/{total} ({report['accuracy'] * 100:.1f}%)")
    return 0 if passed >= int(total * 0.8) else 1


if __name__ == "__main__":
    raise SystemExit(main())
