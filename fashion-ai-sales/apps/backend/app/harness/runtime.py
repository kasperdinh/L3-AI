from __future__ import annotations

import json
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from app.config import AppSettings
from app.db.repository import SalesRepository
from app.harness.hooks import HookRunner, TurnArtifacts
from app.harness.loader import FileLoader
from app.harness.mcp_client import SalesMCPClient
from app.harness.permissions import PermissionGate
from app.llm.adapter import LLMError, TieredLLMRouter
from app.llm.types import LLMMessage, ToolSpec
from app.models import ChatRequest, ChatResponse, UIAction


def _make_action(action_type: str, label: str, payload: Dict[str, Any]) -> UIAction:
    return UIAction(
        id=f"act_{uuid.uuid4().hex[:8]}",
        type=action_type,  # type: ignore[arg-type]
        label=label,
        payload=payload,
    )


class AgentHarness:
    """Bounded runtime harness around LLMs, AGENT.md, lazy SKILL.md, hooks, permissions, and sales-mcp."""

    def __init__(
        self,
        settings: AppSettings,
        repo: SalesRepository,
        llm_router: Optional[TieredLLMRouter] = None,
        loader: Optional[FileLoader] = None,
        mcp_client: Optional[SalesMCPClient] = None,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.llm_router = llm_router or TieredLLMRouter(settings)
        self.loader = loader or FileLoader()
        self.mcp = mcp_client or SalesMCPClient(repo, use_stdio=settings.use_mcp_stdio)
        self._sessions: Dict[str, List[LLMMessage]] = {}

        tools = self.mcp.list_tools()
        self._tool_specs: Dict[str, ToolSpec] = {t.name: t for t in tools}
        self._permission_gate = PermissionGate({t.name: t.permission for t in tools})

    def _build_system_prompt(self, agent_name: str, query: str, events: List[Dict[str, Any]]) -> Tuple[str, List[str]]:
        agent_def = self.loader.load_agent(agent_name)
        always_skills = self.loader.load_always_skills()
        loaded_skills = self.loader.load_triggered_skills(query)

        sections = [agent_def.instructions]
        for sk in always_skills:
            sections.append(sk.body)
        if loaded_skills:
            sections.append("## Kỹ năng đã nạp theo ngữ cảnh")
            for sk in loaded_skills:
                sections.append(f"### Skill: {sk.metadata.name}\n{sk.body}")
            events.append({"step": "skills_loaded", "skills": [s.metadata.name for s in loaded_skills]})
        else:
            events.append({"step": "skills_loaded", "skills": []})

        sections.append(
            "## Quy định phản hồi\n"
            "- Mọi sản phẩm, size, tồn kho và đơn hàng phải lấy từ kết quả tool.\n"
            "- Khi gợi ý sản phẩm, hệ thống sẽ tự render thẻ sản phẩm và nút thao tác từ kết quả tool bạn gọi."
        )
        return "\n\n".join(sections), agent_def.tools

    def run_single_agent(
        self,
        req: ChatRequest,
        agent_name: str = "advisor",
    ) -> ChatResponse:
        trace_id = f"tr_{uuid.uuid4().hex[:10]}"
        started = time.perf_counter()
        events: List[Dict[str, Any]] = [{"step": "harness_start", "agent": agent_name, "session_id": req.session_id}]

        history = self._sessions.setdefault(req.session_id, [])
        trimmed = history[-self.settings.max_history_messages :]
        messages: List[LLMMessage] = list(trimmed) + [LLMMessage(role="user", content=req.message)]

        artifacts = TurnArtifacts()
        prompt_tokens = 0
        completion_tokens = 0
        final_text = ""
        error_payload: Optional[Dict[str, str]] = None
        error_code: Optional[str] = None

        try:
            system_prompt, allowed_tools = self._build_system_prompt(agent_name, req.message, events)
            # In single-agent Phase 2 mode, advisor can also safely inspect cart/orders
            expanded_tools = list(dict.fromkeys(allowed_tools + ["get_cart", "lookup_order"]))
            tool_specs = [self._tool_specs[n] for n in expanded_tools if n in self._tool_specs]
            llm = self.llm_router.get_for_agent(agent_name)

            for turn in range(1, self.settings.max_turns + 1):
                if (prompt_tokens + completion_tokens) >= self.settings.token_budget_per_run:
                    error_code = "TOKEN_BUDGET_EXCEEDED"
                    error_payload = {"code": error_code, "message": "Đã vượt giới hạn token cho một lượt xử lý."}
                    events.append({"step": "budget_exceeded", "total_tokens": prompt_tokens + completion_tokens})
                    break

                resp = llm.complete(system_prompt=system_prompt, messages=messages, tools=tool_specs)
                prompt_tokens += resp.usage.prompt_tokens
                completion_tokens += resp.usage.completion_tokens
                events.append(
                    {
                        "step": "llm_turn",
                        "turn": turn,
                        "model": resp.model,
                        "provider": resp.provider,
                        "stop_reason": resp.stop_reason,
                        "tool_calls": [tc.name for tc in resp.tool_calls],
                        "tokens": resp.usage.total_tokens,
                    }
                )

                if resp.stop_reason == "tool_use" and resp.tool_calls:
                    messages.append(LLMMessage(role="assistant", content=resp.content, tool_calls=resp.tool_calls))
                    for tc in resp.tool_calls:
                        safe_args = HookRunner.validate_pre_tool(tc.name, tc.arguments, req.session_id)
                        perm = self._permission_gate.check(
                            tc.name,
                            safe_args,
                            allowed_tools=expanded_tools,
                            allow_order_creation=False,
                        )
                        if perm.decision == "deny":
                            result_data = {"error": {"code": perm.code, "message": perm.reason}}
                            is_error = True
                            events.append({"step": "permission_denied", "tool": tc.name, "code": perm.code})
                        else:
                            result_data, is_error = self.mcp.call_tool(tc.name, safe_args)
                            HookRunner.collect_post_tool(tc.name, result_data, is_error, artifacts)
                            events.append(
                                {
                                    "step": "tool_call",
                                    "tool": tc.name,
                                    "args": safe_args,
                                    "is_error": is_error,
                                }
                            )

                        messages.append(
                            LLMMessage(
                                role="tool",
                                tool_call_id=tc.id,
                                tool_name=tc.name,
                                content=json.dumps(result_data, ensure_ascii=False),
                            )
                        )
                    continue

                final_text = resp.content.strip()
                break
            else:
                events.append({"step": "max_turns_reached", "max_turns": self.settings.max_turns})
                if not final_text:
                    final_text = "Mình đã thử nhiều bước tra cứu nhưng chưa hoàn tất. Bạn vui lòng nói rõ hơn yêu cầu nhé."

        except LLMError as exc:
            error_code = exc.code
            error_payload = {"code": exc.code, "message": exc.message}
            final_text = f"[{exc.code}] {exc.message}"
            events.append({"step": "llm_error", "code": exc.code, "message": exc.message})
        except Exception as exc:
            error_code = "HARNESS_ERROR"
            error_payload = {"code": error_code, "message": str(exc)}
            final_text = f"[{error_code}] {exc}"
            events.append({"step": "harness_error", "message": str(exc)})

        cart_summary, state = self.repo.get_cart(req.session_id)
        if artifacts.cart_summary is not None:
            cart_summary = artifacts.cart_summary
        if artifacts.state:
            state = artifacts.state  # type: ignore[assignment]

        ui_actions = list(artifacts.ui_actions)
        if state == "confirm" and cart_summary.confirm_token:
            ui_actions.append(
                _make_action(
                    "confirm_payment",
                    "Xác nhận thanh toán (giả lập)",
                    {"confirm_token": cart_summary.confirm_token},
                )
            )
        elif cart_summary.items and state != "paid":
            ui_actions.append(_make_action("proceed_to_checkout", "Tiến hành thanh toán", {}))

        # Persist compact user/assistant turn in session memory when no fatal error occurred
        if not error_payload and final_text:
            history.append(LLMMessage(role="user", content=req.message))
            history.append(LLMMessage(role="assistant", content=final_text))
            self._sessions[req.session_id] = history[-self.settings.max_history_messages :]

        latency_ms = int((time.perf_counter() - started) * 1000)
        resp_obj = ChatResponse(
            session_id=req.session_id,
            trace_id=trace_id,
            reply=final_text,
            state=state,
            citations=artifacts.citations,
            product_cards=list(artifacts.product_cards.values()),
            cart_summary=cart_summary,
            ui_actions=ui_actions,
            order=artifacts.order,
            error=error_payload,
        )
        self.repo.save_trace(
            trace_id=trace_id,
            session_id=req.session_id,
            endpoint="/api/chat",
            request_data=req.model_dump(),
            response_data=resp_obj.model_dump(),
            events=events,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            error_code=error_code,
        )
        return resp_obj
