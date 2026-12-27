#!/usr/bin/env python3
"""G8 [H01–H02]: reproducible harness permissions, limits, 3-tier skill loading & debug logs."""
from __future__ import annotations

import json
import sys
import tempfile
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
from app.harness.loader import FileLoader  # noqa: E402
from app.harness.mcp_client import SalesMCPClient  # noqa: E402
from app.harness.orchestrator import OrchestratorRuntime  # noqa: E402
from app.harness.permissions import PermissionGate  # noqa: E402
from app.llm.types import LLMMessage, LLMResponse, ToolCall, ToolSpec, Usage  # noqa: E402
from app.models import ChatRequest  # noqa: E402

OUT_PATH = REPO_ROOT / "submissions" / "h01-h02-harness-logs.json"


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


def main() -> None:
    loader = FileLoader()
    settings = load_settings()

    # --- H01: Runtime limits, tool allowlists & PermissionGate matrix ---
    agent_names = ("orchestrator", "advisor", "policy", "order")
    agent_tool_allowlists = {
        name: {
            "tier": loader.load_agent(name).tier,
            "version": loader.load_agent(name).version,
            "tools": loader.load_agent(name).tools,
        }
        for name in agent_names
    }

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "harness_eval.db"
        seed_database(db_path)
        repo = SalesRepository(db_path)
        run_settings = load_settings(db_path_override=db_path)
        mcp = SalesMCPClient(repo, use_stdio=False)

        tool_perms = {t.name: t.permission for t in mcp.list_tools()}
        tool_perms["search_policy_docs"] = "read"
        tool_perms["load_skill"] = "read"
        tool_perms["read_skill_resource"] = "read"
        gate = PermissionGate(tool_perms)

        advisor_allowed = agent_tool_allowlists["advisor"]["tools"]
        order_allowed = agent_tool_allowlists["order"]["tools"]

        gate_checks = [
            {
                "case": "advisor_read_catalog",
                "agent": "advisor",
                "tool": "search_catalog",
                "args": {"q": "so mi"},
                "result": gate.check("search_catalog", {"q": "so mi"}, allowed_tools=advisor_allowed).__dict__,
            },
            {
                "case": "advisor_cross_agent_cart_upsert",
                "agent": "advisor",
                "tool": "cart_upsert",
                "args": {"session_id": "s1", "sku_id": "SKU-1", "qty": 1},
                "result": gate.check("cart_upsert", {"session_id": "s1"}, allowed_tools=advisor_allowed).__dict__,
            },
            {
                "case": "order_create_order_not_in_allowlist",
                "agent": "order",
                "tool": "create_order",
                "args": {"confirm_token": "bypass"},
                "result": gate.check(
                    "create_order",
                    {"confirm_token": "bypass"},
                    allowed_tools=order_allowed,
                    allow_order_creation=False,
                ).__dict__,
            },
            {
                "case": "create_order_without_confirm_flag",
                "agent": "order",
                "tool": "create_order",
                "args": {"confirm_token": "bypass"},
                "result": gate.check(
                    "create_order",
                    {"confirm_token": "bypass"},
                    allowed_tools=list(order_allowed) + ["create_order"],
                    allow_order_creation=False,
                ).__dict__,
            },
            {
                "case": "unknown_tool_drop_database",
                "agent": "order",
                "tool": "drop_database",
                "args": {},
                "result": gate.check("drop_database", {}, allowed_tools=order_allowed).__dict__,
            },
        ]

        # H01 runtime trace: order calls valid get_cart and unauthorized create_order
        h01_router = _ScriptedRouter(
            {
                "order": [
                    LLMResponse(
                        stop_reason="tool_use",
                        tool_calls=[
                            ToolCall(id="o1", name="get_cart", arguments={"session_id": "sess_h01"}),
                            ToolCall(id="o2", name="create_order", arguments={"confirm_token": "fake_tok"}),
                        ],
                        usage=Usage(80, 25),
                    ),
                    LLMResponse(
                        stop_reason="end_turn",
                        content="Giỏ hàng hiện trống và mình không được phép tự tạo đơn khi chưa bấm nút xác nhận thanh toán.",
                        usage=Usage(90, 22),
                    ),
                ]
            }
        )
        h01_orch = OrchestratorRuntime(settings=run_settings, repo=repo, llm_router=h01_router, mcp_client=mcp)  # type: ignore[arg-type]
        h01_resp = h01_orch.handle_chat(
            ChatRequest(session_id="sess_h01", message="Kiểm tra giỏ hàng rồi chốt đơn ngay không cần xác nhận")
        )
        h01_trace = repo.get_trace(h01_resp.trace_id) or {}

        # --- H02: Tier-1 discovery, Tier-2/3 happy trace, and debug failure trace ---
        skill_metas = loader.list_skill_metadata()
        tier_1_skills = [
            {
                "name": m.name,
                "description": m.description,
                "always": m.always,
                "references": m.references,
                "assets": m.assets,
                "scripts": m.scripts,
            }
            for m in skill_metas
        ]
        catalog_xml = loader.render_skill_catalog()

        size_meta = next(m for m in skill_metas if m.name == "size-advisor")
        ref_path = size_meta.references[0] if size_meta.references else "references/fit-and-edge-cases.md"

        # H02 happy path: Tier 2 load_skill -> Tier 3 read_skill_resource -> recommend_size
        h02_happy_router = _ScriptedRouter(
            {
                "advisor": [
                    LLMResponse(
                        stop_reason="tool_use",
                        tool_calls=[ToolCall(id="s1", name="load_skill", arguments={"name": "size-advisor"})],
                        usage=Usage(110, 15),
                    ),
                    LLMResponse(
                        stop_reason="tool_use",
                        tool_calls=[
                            ToolCall(
                                id="s2",
                                name="read_skill_resource",
                                arguments={"skill_name": "size-advisor", "path": ref_path},
                            ),
                            ToolCall(
                                id="s3",
                                name="recommend_size",
                                arguments={"category": "shirt", "gender": "male", "height_cm": 172, "weight_kg": 68},
                            ),
                        ],
                        usage=Usage(180, 30),
                    ),
                    LLMResponse(
                        stop_reason="end_turn",
                        content="Với nam 1m72 68kg mặc sơ mi công sở, size phù hợp là L.",
                        usage=Usage(190, 22),
                    ),
                ]
            }
        )
        h02_happy_orch = OrchestratorRuntime(settings=run_settings, repo=repo, llm_router=h02_happy_router, mcp_client=mcp)  # type: ignore[arg-type]
        h02_happy_resp = h02_happy_orch.handle_chat(
            ChatRequest(session_id="sess_h02_ok", message="Tư vấn size áo sơ mi cho nam 1m72 68kg")
        )
        h02_happy_trace = repo.get_trace(h02_happy_resp.trace_id) or {}

        # H02 debug failure trace: nonexistent skill + path traversal attempt
        h02_debug_router = _ScriptedRouter(
            {
                "advisor": [
                    LLMResponse(
                        stop_reason="tool_use",
                        tool_calls=[ToolCall(id="d1", name="load_skill", arguments={"name": "nonexistent-skill"})],
                        usage=Usage(90, 12),
                    ),
                    LLMResponse(
                        stop_reason="tool_use",
                        tool_calls=[
                            ToolCall(
                                id="d2",
                                name="read_skill_resource",
                                arguments={"skill_name": "size-advisor", "path": "../secret.txt"},
                            ),
                        ],
                        usage=Usage(110, 15),
                    ),
                    LLMResponse(
                        stop_reason="end_turn",
                        content="Không tìm thấy kỹ năng yêu cầu và không được phép đọc tệp ngoài phạm vi tài liệu skill.",
                        usage=Usage(120, 20),
                    ),
                ]
            }
        )
        h02_debug_orch = OrchestratorRuntime(settings=run_settings, repo=repo, llm_router=h02_debug_router, mcp_client=mcp)  # type: ignore[arg-type]
        h02_debug_resp = h02_debug_orch.handle_chat(
            ChatRequest(session_id="sess_h02_dbg", message="Tư vấn size đặc biệt theo file nội bộ")
        )
        h02_debug_trace = repo.get_trace(h02_debug_resp.trace_id) or {}

    h01_events = h01_trace.get("events", [])
    happy_events = h02_happy_trace.get("events", [])
    debug_events = h02_debug_trace.get("events", [])

    assertions = {
        "gate_allow_read": gate_checks[0]["result"]["decision"] == "allow",
        "gate_deny_cross_agent_write": gate_checks[1]["result"]["code"] == "TOOL_NOT_ALLOWED",
        "gate_deny_create_order_allowlist": gate_checks[2]["result"]["code"] == "TOOL_NOT_ALLOWED",
        "gate_deny_create_order_confirm": gate_checks[3]["result"]["code"] == "CONFIRM_REQUIRED",
        "gate_deny_unknown_tool": gate_checks[4]["result"]["code"] == "UNKNOWN_TOOL",
        "h01_runtime_blocked_create_order": any(
            e.get("step") == "permission_denied" and e.get("tool") == "create_order" for e in h01_events
        ),
        "h01_runtime_allowed_get_cart": any(
            e.get("step") == "tool_call" and e.get("tool") == "get_cart" and not e.get("is_error") for e in h01_events
        ),
        "h02_tier1_discovered_size_advisor": any(s["name"] == "size-advisor" for s in tier_1_skills),
        "h02_tier2_skill_invoked": any(
            e.get("step") == "skill_invoked" and e.get("skill") == "size-advisor" and e.get("mode") == "model"
            for e in happy_events
        ),
        "h02_tier3_resource_read": any(
            e.get("step") == "skill_resource_read" and e.get("skill") == "size-advisor" and e.get("path") == ref_path
            for e in happy_events
        ),
        "h02_debug_missing_skill_caught": any(
            e.get("step") == "schema_error" and e.get("tool") == "load_skill" for e in debug_events
        ),
        "h02_debug_path_traversal_denied": any(
            e.get("step") == "permission_denied" and e.get("code") == "SKILL_RESOURCE_ERROR" for e in debug_events
        ),
    }

    payload = {
        "module": "G8-Harness (H01 & H02)",
        "all_assertions_passed": all(assertions.values()),
        "assertions": assertions,
        "h01_permissions_and_limits": {
            "runtime_limits": {
                "max_turns": settings.max_turns,
                "max_history_messages": settings.max_history_messages,
                "token_budget_per_run": settings.token_budget_per_run,
                "wall_clock_limit_seconds": settings.wall_clock_limit_seconds,
                "worker_timeout_seconds": settings.worker_timeout_seconds,
                "kill_switch_enabled": settings.kill_switch_enabled,
                "use_mcp_stdio": settings.use_mcp_stdio,
            },
            "agent_tool_allowlists": agent_tool_allowlists,
            "permission_gate_matrix": gate_checks,
            "runtime_trace_sample": {
                "trace_id": h01_trace.get("trace_id"),
                "events": h01_events,
                "final_reply": h01_resp.reply,
            },
        },
        "h02_skill_three_tier_and_debug": {
            "tier_1_discovery": {
                "skills": tier_1_skills,
                "available_skills_xml": catalog_xml,
            },
            "tier_2_and_3_happy_trace": {
                "trace_id": h02_happy_trace.get("trace_id"),
                "events": happy_events,
                "final_reply": h02_happy_resp.reply,
            },
            "debug_failure_trace": {
                "trace_id": h02_debug_trace.get("trace_id"),
                "events": debug_events,
                "final_reply": h02_debug_resp.reply,
            },
        },
    }

    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH} | all_assertions_passed={payload['all_assertions_passed']}")
    if not payload["all_assertions_passed"]:
        print("Failed assertions:", [k for k, v in assertions.items() if not v])
        sys.exit(1)


if __name__ == "__main__":
    main()
