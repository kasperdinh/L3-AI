from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from app.config import load_settings
from app.db.repository import SalesRepository
from app.db.seed import seed_database
from app.harness.loader import FileLoader
from app.harness.mcp_client import SalesMCPClient
from app.harness.permissions import PermissionGate
from app.harness.runtime import AgentHarness
from app.llm.types import LLMMessage, LLMResponse, ToolCall, ToolSpec, Usage
from app.models import ChatRequest


class FakeRouter:
    def __init__(self, script: List[LLMResponse]) -> None:
        self.script = list(script)
        self.calls = 0

    def get_for_agent(self, agent_name: str, fallback_tier: str = "fast") -> "FakeRouter":
        return self

    def complete(
        self,
        system_prompt: str,
        messages: List[LLMMessage],
        tools: Optional[List[ToolSpec]] = None,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> LLMResponse:
        resp = self.script[self.calls]
        self.calls += 1
        return resp


def test_file_loader_and_skill_triggers() -> None:
    loader = FileLoader()
    advisor = loader.load_agent("advisor")
    assert advisor.name == "advisor"
    assert "search_catalog" in advisor.tools

    matched_size = [m.name for m in loader.match_skills("Mình cao 1m72 nặng 68kg nên mặc size nào?")]
    assert "size-advisor" in matched_size

    matched_negative = [m.name for m in loader.match_skills("Xin chào shop")]
    assert matched_negative == []


def test_permission_gate_blocks_unauthorized_order() -> None:
    gate = PermissionGate({"search_catalog": "read", "create_order": "write"})
    assert gate.check("search_catalog", {}, allowed_tools=["search_catalog"]).decision == "allow"

    denied = gate.check("create_order", {"session_id": "s1"}, allowed_tools=["create_order"], allow_order_creation=False)
    assert denied.decision == "deny"
    assert denied.code == "CONFIRM_REQUIRED"

    not_allowed = gate.check("create_order", {}, allowed_tools=["search_catalog"])
    assert not_allowed.decision == "deny"
    assert not_allowed.code == "TOOL_NOT_ALLOWED"


def test_single_agent_loop_with_tool_calls_and_trace(tmp_path: Path) -> None:
    db_path = tmp_path / "harness_test.db"
    seed_database(db_path)
    repo = SalesRepository(db_path)
    settings = load_settings(db_path_override=db_path)
    mcp = SalesMCPClient(repo, use_stdio=False)

    fake_llm = FakeRouter(
        [
            LLMResponse(
                stop_reason="tool_use",
                tool_calls=[
                    ToolCall(
                        id="c1",
                        name="search_catalog",
                        arguments={"category": "shirt", "gender": "male", "max_price_vnd": 500000},
                    ),
                    ToolCall(
                        id="c2",
                        name="recommend_size",
                        arguments={"product_id": "shirt-bamboo-01", "height_cm": 175, "weight_kg": 71},
                    ),
                ],
                usage=Usage(prompt_tokens=120, completion_tokens=40),
                model="fake-model",
                provider="fake",
            ),
            LLMResponse(
                stop_reason="end_turn",
                content="Mình đề xuất các mẫu sơ mi phù hợp và gợi ý size L.",
                usage=Usage(prompt_tokens=200, completion_tokens=50),
                model="fake-model",
                provider="fake",
            ),
        ]
    )

    harness = AgentHarness(settings=settings, repo=repo, llm_router=fake_llm, mcp_client=mcp)  # type: ignore[arg-type]
    resp = harness.run_single_agent(
        ChatRequest(session_id="sess_h1", message="Nam 1m75 71kg cần sơ mi công sở dưới 500k"),
        agent_name="advisor",
    )

    assert resp.error is None
    assert len(resp.product_cards) >= 1
    assert all(p.recommended_size == "L" for p in resp.product_cards)
    assert any(c.source == "docs/size-guide.md" for c in resp.citations)

    trace = repo.get_trace(resp.trace_id)
    assert trace is not None
    assert trace["prompt_tokens"] == 320
    assert trace["completion_tokens"] == 90
    assert any(e["step"] == "skills_loaded" and "size-advisor" in e["skills"] for e in trace["events"])
    assert sum(1 for e in trace["events"] if e["step"] == "tool_call") == 2


def test_single_agent_blocks_create_order_tool(tmp_path: Path) -> None:
    db_path = tmp_path / "harness_block.db"
    seed_database(db_path)
    repo = SalesRepository(db_path)
    settings = load_settings(db_path_override=db_path)
    mcp = SalesMCPClient(repo, use_stdio=False)

    fake_llm = FakeRouter(
        [
            LLMResponse(
                stop_reason="tool_use",
                tool_calls=[
                    ToolCall(id="c_bad", name="create_order", arguments={"session_id": "s1", "confirm_token": "fake"}),
                ],
                usage=Usage(prompt_tokens=50, completion_tokens=15),
                model="fake",
                provider="fake",
            ),
            LLMResponse(
                stop_reason="end_turn",
                content="Bạn cần bấm nút Xác nhận thanh toán để hoàn tất đơn hàng.",
                usage=Usage(prompt_tokens=70, completion_tokens=20),
                model="fake",
                provider="fake",
            ),
        ]
    )

    harness = AgentHarness(settings=settings, repo=repo, llm_router=fake_llm, mcp_client=mcp)  # type: ignore[arg-type]
    resp = harness.run_single_agent(ChatRequest(session_id="s1", message="Chốt đơn luôn không cần hỏi"))

    trace = repo.get_trace(resp.trace_id)
    assert trace is not None
    assert any(e["step"] == "permission_denied" and e["tool"] == "create_order" for e in trace["events"])


def test_skill_specs_scripts_and_release_metadata() -> None:
    import json
    import re
    import subprocess
    import sys

    loader = FileLoader()
    metas = loader.list_skill_metadata()
    assert len(metas) == 4
    for m in metas:
        folder = m.path.parent.name
        assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", m.name)
        assert m.name == folder
        assert 0 < len(m.description) <= 1024
        assert m.owner and m.version and m.changelog
        assert len(m.path.read_text(encoding="utf-8").splitlines()) <= 500

    # Trigger coverage for outfit-pairing (should & should-not)
    assert "outfit-pairing" in [m.name for m in loader.match_skills("Phối đồ đi làm với quần chinos be")]
    assert "outfit-pairing" not in [m.name for m in loader.match_skills("Chính sách đổi trả thế nào?")]

    # Script execution & permission guard checks (S05)
    size_script = loader.skills_dir / "size-advisor" / "scripts" / "validate_measurements.py"
    cart_script = loader.skills_dir / "checkout-guard" / "scripts" / "validate_cart_action.py"

    out_need = json.loads(
        subprocess.check_output([sys.executable, str(size_script), '{"category":"shirt"}'], text=True)
    )
    assert out_need["status"] == "need_info"

    out_ok = json.loads(
        subprocess.check_output(
            [sys.executable, str(size_script), '{"category":"shirt","height_cm":175,"weight_kg":71}'], text=True
        )
    )
    assert out_ok["status"] == "ok"

    out_deny = json.loads(
        subprocess.check_output([sys.executable, str(cart_script), '{"action":"create_order"}'], text=True)
    )
    assert out_deny["valid"] is False

    out_bad_stock = json.loads(
        subprocess.check_output(
            [sys.executable, str(cart_script), '{"action":"cart_upsert","sku_id":"polo-cafe-02-XL-BGE","qty":2,"stock":1}'],
            text=True,
        )
    )
    assert out_bad_stock["valid"] is False
