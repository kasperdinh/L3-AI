from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from fastapi.testclient import TestClient

from app.config import load_settings
from app.db.repository import SalesRepository
from app.db.seed import seed_database
from app.harness.hooks import TurnArtifacts
from app.harness.mcp_client import SalesMCPClient
from app.harness.orchestrator import OrchestratorRuntime
from app.harness.workflow import (
    cross_check_and_merge,
    run_chained_workflow,
)
from app.llm.types import LLMMessage, LLMResponse, ToolSpec, Usage
from app.main import create_app
from app.models import ChatRequest, Citation


class _ScriptedRouter:
    def __init__(self, scripts: Dict[str, List[LLMResponse]]) -> None:
        self.scripts = {k: list(v) for k, v in scripts.items()}

    def get_for_agent(self, agent_name: str, fallback_tier: str = "fast") -> Any:
        scripts = self.scripts

        class _Client:
            model = f"mock-{agent_name}"

            def complete(
                self,
                system_prompt: str,
                messages: List[LLMMessage],
                tools: List[ToolSpec] | None = None,
                tool_choice: str = "auto",
                temperature: float = 0.0,
                max_tokens: int = 1024,
            ) -> LLMResponse:
                queue = scripts.get(agent_name, [])
                if not queue:
                    return LLMResponse(stop_reason="end_turn", content="OK", usage=Usage(10, 5), model=self.model)
                resp = queue.pop(0)
                if not resp.model:
                    resp.model = self.model
                return resp

        return _Client()


def test_w01_chained_workflow_stops_at_mid_gate_and_escalates() -> None:
    # Case 1: Happy path runs both stages and passes all gates
    called_happy: List[str] = []
    happy = run_chained_workflow(
        query="Tư vấn áo sơ mi và phí ship",
        router_fn=lambda q: (["advisor", "policy"], "task", 0.95),
        stage_runner_fn=lambda w, q: (
            called_happy.append(w) or ("Gợi ý áo sơ mi cotton thoáng khí.", None)
            if w == "advisor"
            else (called_happy.append(w) or ("Đơn từ 500.000đ được miễn phí vận chuyển.", None))
        ),
    )
    assert happy.status == "completed"
    assert called_happy == ["advisor", "policy"]
    assert all(g.passed for g in happy.gates)

    # Case 2: Mid-stage gate failure stops immediately; downstream stage must NOT execute
    called_mid: List[str] = []

    def _failing_mid_runner(worker: str, q: str) -> tuple[str, str | None]:
        called_mid.append(worker)
        if worker == "advisor":
            return "", "WORKER_TIMEOUT"
        return "Should never run", None

    mid_stop = run_chained_workflow(
        query="Tư vấn sơ mi rồi thêm giỏ hàng",
        router_fn=lambda q: (["advisor", "order"], "task", 0.92),
        stage_runner_fn=_failing_mid_runner,
    )
    assert mid_stop.status == "stopped_at_gate"
    assert called_mid == ["advisor"]
    assert mid_stop.dead_letter is not None
    assert mid_stop.dead_letter["skipped_workers"] == ["order"]
    assert "CSKH" in mid_stop.final_reply

    # Case 3: Low confidence route escalates without invoking any worker
    called_low: List[str] = []
    low_conf = run_chained_workflow(
        query="xyz",
        router_fn=lambda q: (["advisor"], "cannot_extract", 0.40),
        stage_runner_fn=lambda w, q: (called_low.append(w) or ("", None)),
    )
    assert low_conf.status == "escalated"
    assert called_low == []
    assert low_conf.dead_letter is not None
    assert low_conf.dead_letter["reason"] == "CANNOT_EXTRACT_INTENT"


def test_w02_cross_check_fan_in_deduplicates_detects_conflicts_and_scores_rubric() -> None:
    artifacts = TurnArtifacts(
        citations=[Citation(source="docs/shipping-faq.md", section="Phí vận chuyển")],
    )
    worker_outputs = [
        (
            "advisor",
            "Áo Polo Pique Công sở Thanh Lịch giá 329.000đ.\n"
            "Đơn từ 500.000đ được miễn phí vận chuyển toàn quốc cho mọi đơn hàng.\n"
            "Đơn từ 300.000đ được freeship nhanh.",
        ),
        (
            "policy",
            "Đơn từ 500.000đ được miễn phí vận chuyển toàn quốc cho mọi đơn hàng.\n"
            "Đổi trả trong 14 ngày nếu còn nguyên tem mác.",
        ),
    ]
    merged, report = cross_check_and_merge(worker_outputs, artifacts=artifacts)
    assert report["deduplicated_lines"] >= 1
    assert any(c.startswith("freeship_threshold_mismatch:") for c in report["conflicts"])
    assert report["score"] == 6
    assert "300.000đ" not in merged
    assert "500.000đ" in merged
    assert "Tư vấn sản phẩm:" in merged
    assert "Chính sách & bảo quản:" in merged


def test_orchestrator_emits_workflow_gate_and_fan_in_evaluated(tmp_path: Path) -> None:
    db_path = tmp_path / "wf_orch.db"
    seed_database(db_path)
    repo = SalesRepository(db_path)
    settings = load_settings(db_path_override=db_path)
    mcp = SalesMCPClient(repo, use_stdio=False)

    router = _ScriptedRouter(
        {
            "advisor": [
                LLMResponse(
                    stop_reason="end_turn",
                    content="Áo Polo Pique giá 329.000đ.\nĐơn từ 500.000đ được miễn phí vận chuyển toàn quốc.",
                    usage=Usage(120, 40),
                )
            ],
            "policy": [
                LLMResponse(
                    stop_reason="end_turn",
                    content="Đơn từ 500.000đ được miễn phí vận chuyển toàn quốc.",
                    usage=Usage(80, 25),
                )
            ],
        }
    )
    orch = OrchestratorRuntime(settings=settings, repo=repo, llm_router=router, mcp_client=mcp)  # type: ignore[arg-type]
    resp = orch.handle_chat(
        ChatRequest(session_id="sess_wf", message="Tư vấn áo polo và chính sách freeship")
    )
    trace = repo.get_trace(resp.trace_id)
    assert trace is not None
    steps = [ev["step"] for ev in trace["events"]]
    assert "workflow_gate" in steps
    assert "fan_in_evaluated" in steps
    fan_in = next(ev for ev in trace["events"] if ev["step"] == "fan_in_evaluated")
    assert fan_in["deduplicated_lines"] >= 1
    assert fan_in["score"] == 6


def test_w03_feedback_endpoint_persists_and_redacts_secrets(tmp_path: Path) -> None:
    db_path = tmp_path / "fb.db"
    seed_database(db_path)
    app = create_app(db_path=db_path, use_agent_harness=False)
    client = TestClient(app)

    res = client.post(
        "/api/feedback",
        json={
            "trace_id": "tr_demo01",
            "session_id": "sess_fb",
            "rating": "down",
            "comment": "Lỗi debug sk-1234567890abcdef",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "sk-1234567890abcdef" not in (body["feedback"]["comment"] or "")
    assert body["feedback"]["rating"] == "down"

    bad = client.post(
        "/api/feedback",
        json={"trace_id": "tr_demo01", "session_id": "sess_fb", "rating": "maybe"},
    )
    assert bad.status_code == 422


def test_w04_ops_metrics_computes_slo_and_cost_per_model(tmp_path: Path) -> None:
    db_path = tmp_path / "ops.db"
    seed_database(db_path)
    app = create_app(db_path=db_path, use_agent_harness=False)
    repo: SalesRepository = app.state.repo
    settings = app.state.settings

    repo.save_trace(
        trace_id="tr_m1",
        session_id="sess_ops",
        endpoint="/api/chat",
        request_data={"message": "hi"},
        response_data={"reply": "hello"},
        events=[{"step": "worker_turn", "model": settings.fast.model, "tokens": 1000}],
        prompt_tokens=800,
        completion_tokens=200,
        latency_ms=420,
        error_code=None,
    )
    repo.save_trace(
        trace_id="tr_m2",
        session_id="sess_ops",
        endpoint="/api/chat",
        request_data={"message": "polo"},
        response_data={"reply": "ok"},
        events=[
            {"step": "worker_turn", "model": settings.balanced.model.replace("-high", ""), "tokens": 1500},
            {"step": "worker_turn", "model": settings.fast.model, "tokens": 500},
        ],
        prompt_tokens=1500,
        completion_tokens=500,
        latency_ms=1800,
        error_code=None,
    )
    repo.save_feedback("tr_m1", "sess_ops", "up")
    repo.save_feedback("tr_m2", "sess_ops", "down", "Hơi dài")

    client = TestClient(app)
    res = client.get("/api/ops/metrics?days=30")
    assert res.status_code == 200
    data = res.json()
    assert data["total_requests"] == 2
    assert data["error_rate"] == 0.0
    assert data["latency_p50_ms"] >= 420
    assert data["latency_p95_ms"] >= data["latency_p50_ms"]
    assert settings.fast.model in data["by_model"]
    balanced_key = settings.balanced.model.replace("-high", "")
    assert balanced_key in data["by_model"]
    assert data["by_model"][balanced_key]["price_per_1m_in_usd"] == settings.balanced.price_per_1m_input_usd
    assert data["total_est_cost_usd"] > 0
    assert data["feedback"] == {"total": 2, "up": 1, "down": 1, "positive_rate": 0.5}
    assert data["slo"]["overall_ok"] is True

    meta_res = client.get("/api/meta")
    assert meta_res.status_code == 200
    assert meta_res.json()["owner"] == "BaoDN7"
    assert "pricing_usd_per_1m" in meta_res.json()
