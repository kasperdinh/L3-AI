from __future__ import annotations

import json
import os
import queue
import threading
from pathlib import Path
from typing import Any, Iterator, Optional

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.config import load_settings
from app.db.repository import DomainError, SalesRepository
from app.harness.orchestrator import OrchestratorRuntime
from app.harness.runtime import AgentHarness
from app.models import ActionRequest, ChatRequest, ChatResponse, FeedbackRequest
from app.rag.retriever import RAGRetriever
from app.services import SalesService
from app.turnstile import (
    TURNSTILE_SESSION_COOKIE,
    create_turnstile_session_token,
    extract_remote_ip,
    get_session_cookie,
    get_session_ttl_seconds,
    is_cookie_secure,
    is_turnstile_enabled,
    require_turnstile_access,
    verify_turnstile_session_token,
    verify_turnstile_token,
)


class TurnstileVerifyRequest(BaseModel):
    token: Optional[str] = Field(default=None, max_length=4096)


class SizeRecommendRequest(BaseModel):
    product_id: Optional[str] = None
    category: Optional[str] = None
    gender: str = "male"
    fit: str = "regular"
    height_cm: Optional[int] = None
    weight_kg: Optional[int] = None
    chest_cm: Optional[int] = None
    waist_cm: Optional[int] = None
    hip_cm: Optional[int] = None
    prefer_loose: bool = False


def create_app(
    db_path: Optional[Path] = None,
    harness: Optional[AgentHarness] = None,
    orchestrator: Optional[OrchestratorRuntime] = None,
    use_agent_harness: bool = True,
    use_orchestrator: bool = True,
) -> FastAPI:
    settings = load_settings(db_path_override=db_path)
    repo = SalesRepository(settings.db_path)
    service = SalesService(repo)
    rag = RAGRetriever()
    active_harness = harness if harness is not None else (AgentHarness(settings, repo) if use_agent_harness else None)
    active_orchestrator = (
        orchestrator
        if orchestrator is not None
        else (OrchestratorRuntime(settings, repo, rag_retriever=rag) if (use_agent_harness and use_orchestrator) else None)
    )

    app = FastAPI(title="Mini AI Sales & Advisory API", version="0.3.0")
    app.state.settings = settings
    app.state.repo = repo
    app.state.service = service
    app.state.rag = rag
    app.state.harness = active_harness
    app.state.orchestrator = active_orchestrator

    raw_cors = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
    )
    cors_origins = [o.strip() for o in raw_cors.split(",") if o.strip()]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/products")
    def list_products(
        q: Optional[str] = None,
        category: Optional[str] = None,
        gender: Optional[str] = None,
        fit: Optional[str] = None,
        color: Optional[str] = None,
        feature: Optional[str] = None,
        max_price: Optional[int] = Query(default=None, ge=0),
        limit: int = Query(default=20, ge=1, le=50),
    ) -> dict[str, Any]:
        items = repo.search_products(
            q=q,
            category=category,
            gender=gender,
            fit=fit,
            color=color,
            feature=feature,
            max_price_vnd=max_price,
            limit=limit,
        )
        return {"items": [item.model_dump() for item in items], "total": len(items)}

    @app.get("/api/products/{product_id}")
    def get_product(product_id: str) -> dict[str, Any]:
        product = repo.get_product_description(product_id)
        if not product:
            raise HTTPException(status_code=404, detail={"code": "PRODUCT_NOT_FOUND", "message": f"Không tìm thấy '{product_id}'."})
        return product

    @app.post("/api/size-recommend")
    def recommend_size(req: SizeRecommendRequest) -> dict[str, Any]:
        try:
            return repo.recommend_size(**req.model_dump())
        except DomainError as exc:
            raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})

    @app.get("/api/cart/{session_id}")
    def get_cart(session_id: str) -> dict[str, Any]:
        cart, state = repo.get_cart(session_id)
        return {"session_id": session_id, "state": state, "cart_summary": cart.model_dump()}

    @app.get("/api/orders/{order_id}")
    def get_order(order_id: str) -> dict[str, Any]:
        order = repo.get_order(order_id)
        if not order:
            raise HTTPException(status_code=404, detail={"code": "ORDER_NOT_FOUND", "message": f"Không tìm thấy đơn '{order_id}'."})
        return order.model_dump()

    @app.get("/api/traces/{trace_id}")
    def get_trace(trace_id: str) -> dict[str, Any]:
        trace = repo.get_trace(trace_id)
        if not trace:
            raise HTTPException(status_code=404, detail={"code": "TRACE_NOT_FOUND", "message": f"Không tìm thấy trace '{trace_id}'."})
        return trace

    @app.get("/api/rag/search")
    def rag_search(
        q: str = Query(..., min_length=1),
        top_k: int = Query(default=3, ge=1, le=10),
        doc_type: Optional[str] = None,
    ) -> dict[str, Any]:
        return rag.search(query=q, top_k=top_k, doc_type=doc_type)

    @app.get("/api/auth/turnstile-status")
    def turnstile_status(request: Request) -> dict[str, Any]:
        enabled = is_turnstile_enabled()
        verified = (not enabled) or verify_turnstile_session_token(get_session_cookie(request))
        return {
            "enabled": enabled,
            "verified": verified,
            "ttl_seconds": get_session_ttl_seconds(),
        }

    @app.post("/api/auth/verify-turnstile")
    def verify_turnstile(req: TurnstileVerifyRequest, request: Request, response: Response) -> dict[str, Any]:
        if not is_turnstile_enabled():
            return {"verified": True, "expires_in": get_session_ttl_seconds()}

        remote_ip = extract_remote_ip(request)
        if not verify_turnstile_token(req.token, remote_ip=remote_ip):
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "TURNSTILE_FAILED",
                    "message": "Xác thực bảo mật thất bại. Vui lòng thử lại.",
                },
            )

        session_token, ttl = create_turnstile_session_token()
        response.set_cookie(
            key=TURNSTILE_SESSION_COOKIE,
            value=session_token,
            max_age=ttl,
            httponly=True,
            samesite="lax",
            secure=is_cookie_secure(request),
            path="/",
        )
        return {"verified": True, "expires_in": ttl}

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(req: ChatRequest, request: Request) -> ChatResponse:
        require_turnstile_access(request, fallback_token=req.turnstile_token)
        if active_orchestrator is not None:
            return active_orchestrator.handle_chat(req)
        if active_harness is not None:
            return active_harness.run_single_agent(req, agent_name="advisor")
        return service.handle_chat_foundation(req)

    @app.post("/api/chat/stream")
    def chat_stream(req: ChatRequest, request: Request) -> StreamingResponse:
        """Streams real-time agent execution steps via Server-Sent Events (SSE)."""
        require_turnstile_access(request, fallback_token=req.turnstile_token)
        q: "queue.Queue[Optional[tuple[str, dict[str, Any]]]]" = queue.Queue()

        def on_event(ev: dict[str, Any]) -> None:
            q.put(("step", ev))

        def worker() -> None:
            try:
                if active_orchestrator is not None:
                    resp = active_orchestrator.handle_chat(req, event_callback=on_event)
                elif active_harness is not None:
                    resp = active_harness.run_single_agent(req, agent_name="advisor")
                else:
                    resp = service.handle_chat_foundation(req)
                q.put(("final", resp.model_dump()))
            except Exception as exc:
                q.put(("error", {"code": "STREAM_ERROR", "message": str(exc)}))
            finally:
                q.put(None)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

        def event_gen() -> Iterator[str]:
            while True:
                item = q.get()
                if item is None:
                    break
                ev_type, data = item
                yield f"event: {ev_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            event_gen(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/meta")
    def meta() -> dict[str, Any]:
        return {
            "version": "0.3.0",
            "owner": "BaoDN7",
            "kill_switch_enabled": settings.kill_switch_enabled,
            "mode": "orchestrator" if active_orchestrator is not None else ("single_agent" if active_harness is not None else "foundation"),
            "fast_model": settings.fast.model,
            "fast_provider": settings.fast.provider,
            "balanced_model": settings.balanced.model,
            "balanced_provider": settings.balanced.provider,
            "pricing_usd_per_1m": {
                "fast": {
                    "input": settings.fast.price_per_1m_input_usd,
                    "output": settings.fast.price_per_1m_output_usd,
                },
                "balanced": {
                    "input": settings.balanced.price_per_1m_input_usd,
                    "output": settings.balanced.price_per_1m_output_usd,
                },
            },
            "agent_tiers": settings.agent_tiers,
            "mcp_stdio": settings.use_mcp_stdio,
            "rag_chunks": len(rag.chunks),
            "skills": (
                [m.name for m in active_harness.loader.list_skill_metadata()]
                if active_harness is not None
                else []
            ),
        }

    @app.post("/api/feedback")
    def submit_feedback(req: FeedbackRequest) -> dict[str, Any]:
        try:
            saved = repo.save_feedback(
                trace_id=req.trace_id,
                session_id=req.session_id,
                rating=req.rating,
                comment=req.comment,
            )
            return {"status": "ok", "feedback": saved}
        except DomainError as exc:
            raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})

    @app.get("/api/ops/metrics")
    def ops_metrics(days: int = Query(default=30, ge=1, le=365)) -> dict[str, Any]:
        return repo.get_ops_metrics(pricing=settings.pricing_map(), window_days=days)

    @app.post("/api/actions", response_model=ChatResponse)
    def actions(req: ActionRequest, request: Request) -> ChatResponse:
        require_turnstile_access(request)
        return service.handle_action(req)

    return app


app = create_app()
