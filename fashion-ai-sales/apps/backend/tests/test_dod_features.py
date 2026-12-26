from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path
from typing import List, Optional

from app.config import load_settings
from app.db.repository import SalesRepository
from app.db.seed import seed_database
from app.harness.hooks import redact_secrets
from app.harness.loader import FileLoader
from app.harness.mcp_client import SalesMCPClient
from app.harness.orchestrator import OrchestratorRuntime, PlanStep, compact_history_for_budget
from app.llm.types import LLMMessage, LLMResponse, ToolCall, ToolSpec, Usage
from app.models import ChatRequest
from app.rag.retriever import RAGRetriever


def test_secret_redaction_and_skill_lifecycle_fields() -> None:
    scrubbed = redact_secrets(
        {"api_key": "sk-abc1234567890", "note": "Authorization: Bearer token_secret_987654"}
    )
    assert scrubbed["api_key"] == "[REDACTED]"
    assert "token_secret_987654" not in scrubbed["note"]

    loader = FileLoader()
    for meta in loader.list_skill_metadata():
        assert meta.status == "active"
        assert meta.deprecated_at is None


def test_context_compaction_and_plan_step() -> None:
    step = PlanStep(worker="advisor", goal="Tìm áo sơ mi", done_when="Có ít nhất 1 sản phẩm phù hợp")
    assert step.worker == "advisor"
    long_hist = [LLMMessage(role="user", content="x" * 1000) for _ in range(8)]
    compacted = compact_history_for_budget(long_hist, max_chars=2000)
    assert len(compacted) == 5
    assert "Tóm tắt hội thoại trước" in compacted[0].content


def test_kill_switch_and_idempotency_and_no_progress(tmp_path: Path) -> None:
    db_path = tmp_path / "dod_test.db"
    seed_database(db_path)
    repo = SalesRepository(db_path)
    mcp = SalesMCPClient(repo, use_stdio=False)

    # 1. Kill switch blocks LLM calls cleanly
    ks_settings = replace(load_settings(db_path_override=db_path), kill_switch_enabled=True)
    orch_ks = OrchestratorRuntime(settings=ks_settings, repo=repo, llm_router=object(), mcp_client=mcp)  # type: ignore[arg-type]
    r_ks = orch_ks.handle_chat(ChatRequest(session_id="s_ks", message="Tìm áo sơ mi"))
    assert r_ks.error is not None and r_ks.error["code"] == "SERVICE_PAUSED"

    # 2. Idempotent write replay does not double-increment cart qty
    class IdemLLM:
        def __init__(self) -> None:
            self.step = 0

        def complete(
            self,
            system_prompt: str,
            messages: List[LLMMessage],
            tools: Optional[List[ToolSpec]] = None,
            temperature: float = 0.0,
            max_tokens: int = 500,
        ) -> LLMResponse:
            self.step += 1
            if self.step == 1:
                return LLMResponse(
                    stop_reason="tool_use",
                    tool_calls=[
                        ToolCall(
                            id="i1",
                            name="cart_upsert",
                            arguments={"sku_id": "polo-cafe-02-XL-BGE", "qty": 1, "additive": True, "idempotency_key": "retry-1"},
                        ),
                        ToolCall(
                            id="i2",
                            name="cart_upsert",
                            arguments={"sku_id": "polo-cafe-02-XL-BGE", "qty": 1, "additive": True, "idempotency_key": "retry-1"},
                        ),
                    ],
                    usage=Usage(10, 5),
                )
            return LLMResponse(stop_reason="end_turn", content="Đã thêm 1 áo polo.", usage=Usage(10, 5))

    class Router:
        def get_for_agent(self, agent_name: str, fallback_tier: str = "fast"):
            return IdemLLM()

    base_settings = load_settings(db_path_override=db_path)
    orch_idem = OrchestratorRuntime(settings=base_settings, repo=repo, llm_router=Router(), mcp_client=mcp)  # type: ignore[arg-type]
    r_idem = orch_idem.handle_chat(ChatRequest(session_id="s_idem", message="Thêm vào giỏ"))
    assert r_idem.cart_summary is not None
    assert r_idem.cart_summary.items[0].qty == 1
    tr_idem = repo.get_trace(r_idem.trace_id)
    assert tr_idem is not None
    assert any(e.get("idempotent_replay") is True for e in tr_idem["events"])

    # 3. No-progress detection stops repeated failing tool calls
    class StuckLLM:
        def complete(
            self,
            system_prompt: str,
            messages: List[LLMMessage],
            tools: Optional[List[ToolSpec]] = None,
            temperature: float = 0.0,
            max_tokens: int = 500,
        ) -> LLMResponse:
            return LLMResponse(
                stop_reason="tool_use",
                tool_calls=[ToolCall(id="bad", name="check_sku_stock", arguments={"sku_id": "BAD-SKU"})],
                usage=Usage(10, 5),
            )

    class StuckRouter:
        def get_for_agent(self, agent_name: str, fallback_tier: str = "fast"):
            return StuckLLM()

    orch_stuck = OrchestratorRuntime(settings=base_settings, repo=repo, llm_router=StuckRouter(), mcp_client=mcp)  # type: ignore[arg-type]
    r_stuck = orch_stuck.handle_chat(ChatRequest(session_id="s_stuck", message="Kiểm tra giỏ hàng"))
    assert r_stuck.error is not None and r_stuck.error["code"] == "NO_PROGRESS_DETECTED"


def test_parallel_worker_timeout_degrades_gracefully(tmp_path: Path) -> None:
    db_path = tmp_path / "timeout_test.db"
    seed_database(db_path)
    repo = SalesRepository(db_path)
    mcp = SalesMCPClient(repo, use_stdio=False)
    settings = replace(load_settings(db_path_override=db_path), worker_timeout_seconds=0.1)

    class SlowLLM:
        def complete(self, *args, **kwargs) -> LLMResponse:
            time.sleep(0.5)
            return LLMResponse(stop_reason="end_turn", content="Chậm.", usage=Usage(1, 1))

    class FastLLM:
        def complete(self, *args, **kwargs) -> LLMResponse:
            return LLMResponse(stop_reason="end_turn", content="Đổi trả 14 ngày.", usage=Usage(10, 5))

    class TimeoutRouter:
        def get_for_agent(self, agent_name: str, fallback_tier: str = "fast"):
            return SlowLLM() if agent_name == "advisor" else FastLLM()

    orch = OrchestratorRuntime(settings=settings, repo=repo, llm_router=TimeoutRouter(), mcp_client=mcp)  # type: ignore[arg-type]
    resp = orch.handle_chat(ChatRequest(session_id="s_to", message="Tìm polo và cho hỏi đổi trả"))
    assert "Đổi trả 14 ngày." in resp.reply
    assert "quá thời gian" in resp.reply
    assert resp.error is not None and resp.error["code"] == "WORKER_TIMEOUT"


def test_rag_chunk_metadata_has_title_and_updated_date() -> None:
    rag = RAGRetriever()
    res = rag.search("chính sách đổi trả 14 ngày")
    assert res["abstain"] is False
    hit = res["hits"][0]
    assert hit["chunk_id"]
    assert hit["title"]
    assert len(hit["updated_date"]) == 10


def test_long_term_memory_tools_and_plan_replanning(tmp_path: Path) -> None:
    import pytest
    from app.db.repository import DomainError

    db_path = tmp_path / "mem_replan.db"
    seed_database(db_path)
    repo = SalesRepository(db_path)

    # Scoped upsert (overwrites instead of appending) + source/date + credential guard
    m1 = repo.upsert_user_memory("user_a", "preferred_fit", "slim", source="chat")
    assert m1["value"] == "slim" and m1["source"] == "chat" and m1["updated_at"]
    m2 = repo.upsert_user_memory("user_a", "preferred_fit", "regular", source="size_check")
    assert m2["value"] == "regular"
    assert len(repo.get_user_memories("user_a")) == 1
    assert repo.get_user_memories("user_b") == []
    with pytest.raises(DomainError) as exc:
        repo.upsert_user_memory("user_a", "api_key", "sk-secret-123456")
    assert exc.value.code == "CREDENTIAL_NOT_ALLOWED"

    # Execution plan + replan emitted on worker failure
    settings = replace(load_settings(db_path_override=db_path), worker_timeout_seconds=0.1)
    mcp = SalesMCPClient(repo, use_stdio=False)

    class SlowLLM:
        def complete(self, *args, **kwargs) -> LLMResponse:
            time.sleep(0.4)
            return LLMResponse(stop_reason="end_turn", content="late", usage=Usage(1, 1))

    class FastMemLLM:
        def __init__(self) -> None:
            self.n = 0

        def complete(self, *args, **kwargs) -> LLMResponse:
            self.n += 1
            if self.n == 1:
                return LLMResponse(
                    stop_reason="tool_use",
                    tool_calls=[
                        ToolCall(id="m1", name="save_user_memory", arguments={"key": "favorite_color", "value": "Trắng"})
                    ],
                    usage=Usage(5, 5),
                )
            return LLMResponse(stop_reason="end_turn", content="Đã lưu màu yêu thích.", usage=Usage(5, 5))

    class Router:
        def __init__(self) -> None:
            self.adv = FastMemLLM()

        def get_for_agent(self, agent_name: str, fallback_tier: str = "fast"):
            return self.adv if agent_name == "advisor" else SlowLLM()

    orch = OrchestratorRuntime(settings=settings, repo=repo, llm_router=Router(), mcp_client=mcp)  # type: ignore[arg-type]
    r = orch.handle_chat(ChatRequest(session_id="sess_mem", message="Tìm polo và cho hỏi đổi trả"))
    tr = repo.get_trace(r.trace_id)
    assert tr is not None
    assert any(e["step"] == "execution_plan" for e in tr["events"])
    assert any(e["step"] == "replan" and e["failed_worker"] == "policy" for e in tr["events"])
    assert any(e["step"] == "memory_updated" and e["key"] == "favorite_color" for e in tr["events"])
    assert repo.get_user_memories("sess_mem")[0]["value"] == "Trắng"


def test_secret_redaction_in_reply_and_tool_payload(tmp_path: Path) -> None:
    from app.harness.orchestrator import clean_customer_reply

    # 1. Customer-facing reply strips leaked secrets
    cleaned = clean_customer_reply("Key của bạn là sk-live1234567890 và Bearer secret_token_987654321.")
    assert "sk-live1234567890" not in cleaned
    assert "secret_token_987654321" not in cleaned
    assert "[REDACTED_KEY]" in cleaned

    # 2. Post-tool redaction scrubs secrets before returning tool_result to LLM
    db_path = tmp_path / "post_redact.db"
    seed_database(db_path)
    repo = SalesRepository(db_path)
    settings = load_settings(db_path_override=db_path)
    mcp = SalesMCPClient(repo, use_stdio=False)
    seen_tool_msgs: List[str] = []

    class LeakyOrderLLM:
        def __init__(self) -> None:
            self.turn = 0

        def complete(
            self,
            system_prompt: str,
            messages: List[LLMMessage],
            tools: Optional[List[ToolSpec]] = None,
            temperature: float = 0.0,
            max_tokens: int = 500,
        ) -> LLMResponse:
            for m in messages:
                if m.role == "tool":
                    seen_tool_msgs.append(m.content)
            self.turn += 1
            if self.turn == 1:
                return LLMResponse(
                    stop_reason="tool_use",
                    tool_calls=[
                        ToolCall(
                            id="leak1",
                            name="lookup_order",
                            arguments={"order_id": "ORD-sk-fakeleak12345678"},
                        )
                    ],
                    usage=Usage(5, 5),
                )
            return LLMResponse(stop_reason="end_turn", content="Không tìm thấy đơn hàng.", usage=Usage(5, 5))

    class Router:
        def __init__(self) -> None:
            self.ord = LeakyOrderLLM()

        def get_for_agent(self, agent_name: str, fallback_tier: str = "fast"):
            return self.ord

    orch = OrchestratorRuntime(settings=settings, repo=repo, llm_router=Router(), mcp_client=mcp)  # type: ignore[arg-type]
    orch.handle_chat(ChatRequest(session_id="s_redact", message="Tra cứu đơn hàng"))
    assert seen_tool_msgs
    assert all("sk-fakeleak12345678" not in msg for msg in seen_tool_msgs)
