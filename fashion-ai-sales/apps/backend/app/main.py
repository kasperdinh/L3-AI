from __future__ import annotations

import json
import logging
import queue
import threading
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, AsyncIterator, Callable, Iterator, Optional

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.config import AppSettings, load_settings
from app.db.repository import DomainError, SalesRepository
from app.harness.orchestrator import OrchestratorRuntime
from app.harness.runtime import AgentHarness
from app.models import ActionRequest, ChatRequest, ChatResponse, FeedbackRequest
from app.rag.retriever import RAGRetriever
from app.services import SalesService
from app.turnstile import (
    TURNSTILE_SESSION_COOKIE,
    TurnstileService,
    TurnstileVerificationError,
    extract_remote_ip,
    get_session_token_from_request,
)

logger = logging.getLogger(__name__)


class TurnstileVerifyRequest(BaseModel):
    """Request payload for one-time Turnstile verification."""

    token: Optional[str] = Field(default=None, max_length=4096)


class SizeRecommendRequest(BaseModel):
    """Request payload for rule-based size recommendation."""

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


def get_turnstile_service(request: Request) -> TurnstileService:
    """Resolve the application-scoped ``TurnstileService`` instance."""
    return request.app.state.turnstile_service


TurnstileServiceDep = Annotated[TurnstileService, Depends(get_turnstile_service)]


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": {"code": exc.code, "message": exc.message}},
        )


def _register_request_id_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def add_request_id(request: Request, call_next: Callable[[Request], Any]) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        response: Response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


def _build_turnstile_http_client(settings: AppSettings) -> httpx.Client:
    return httpx.Client(
        timeout=httpx.Timeout(settings.turnstile.verify_timeout_seconds, connect=3.0),
    )


def create_app(
    db_path: Optional[Path] = None,
    harness: Optional[AgentHarness] = None,
    orchestrator: Optional[OrchestratorRuntime] = None,
    use_agent_harness: bool = True,
    use_orchestrator: bool = True,
    settings_override: Optional[AppSettings] = None,
) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = settings_override if settings_override is not None else load_settings(db_path_override=db_path)
    repo = SalesRepository(settings.db_path)
    service = SalesService(repo)
    rag = RAGRetriever()
    active_harness = harness if harness is not None else (AgentHarness(settings, repo) if use_agent_harness else None)
    active_orchestrator = (
        orchestrator
        if orchestrator is not None
        else (OrchestratorRuntime(settings, repo, rag_retriever=rag) if (use_agent_harness and use_orchestrator) else None)
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        http_client = _build_turnstile_http_client(settings)
        app.state.turnstile_service = TurnstileService(settings.turnstile, http_client=http_client)
        try:
            yield
        finally:
            http_client.close()

    app = FastAPI(title="Mini AI Sales & Advisory API", version="0.3.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.repo = repo
    app.state.service = service
    app.state.rag = rag
    app.state.harness = active_harness
    app.state.orchestrator = active_orchestrator
    # Default service for contexts that do not enter lifespan (e.g., direct TestClient calls)
    app.state.turnstile_service = TurnstileService(settings.turnstile)

    _register_exception_handlers(app)
    _register_request_id_middleware(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID", "X-Turnstile-Session"],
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
            raise HTTPException(
                status_code=404,
                detail={"code": "PRODUCT_NOT_FOUND", "message": f"Không tìm thấy '{product_id}'."},
            )
        return product

    @app.post("/api/size-recommend")
    def recommend_size(req: SizeRecommendRequest) -> dict[str, Any]:
        return repo.recommend_size(**req.model_dump())

    @app.get("/api/cart/{session_id}")
    def get_cart(session_id: str) -> dict[str, Any]:
        cart, state = repo.get_cart(session_id)
        return {"session_id": session_id, "state": state, "cart_summary": cart.model_dump()}

    @app.get("/api/orders/{order_id}")
    def get_order(order_id: str) -> dict[str, Any]:
        order = repo.get_order(order_id)
        if not order:
            raise HTTPException(
                status_code=404,
                detail={"code": "ORDER_NOT_FOUND", "message": f"Không tìm thấy đơn '{order_id}'."},
            )
        return order.model_dump()

    @app.get("/api/traces/{trace_id}")
    def get_trace(trace_id: str) -> dict[str, Any]:
        trace = repo.get_trace(trace_id)
        if not trace:
            raise HTTPException(
                status_code=404,
                detail={"code": "TRACE_NOT_FOUND", "message": f"Không tìm thấy trace '{trace_id}'."},
            )
        return trace

    @app.get("/api/rag/search")
    def rag_search(
        q: str = Query(..., min_length=1),
        top_k: int = Query(default=3, ge=1, le=10),
        doc_type: Optional[str] = None,
    ) -> dict[str, Any]:
        return rag.search(query=q, top_k=top_k, doc_type=doc_type)

    @app.get("/api/auth/turnstile-status")
    def turnstile_status(request: Request, turnstile: TurnstileServiceDep) -> dict[str, Any]:
        verified = (not turnstile.enabled) or turnstile.verify_session_token(
            get_session_token_from_request(request)
        )
        return {
            "enabled": turnstile.enabled,
            "verified": verified,
            "ttl_seconds": turnstile.session_ttl_seconds,
        }

    @app.post("/api/auth/verify-turnstile")
    def verify_turnstile(
        req: TurnstileVerifyRequest,
        request: Request,
        response: Response,
        turnstile: TurnstileServiceDep,
    ) -> dict[str, Any]:
        if not turnstile.enabled:
            return {"verified": True, "expires_in": turnstile.session_ttl_seconds}

        remote_ip = extract_remote_ip(request)
        if not turnstile.verify_challenge_token(req.token, remote_ip=remote_ip):
            raise TurnstileVerificationError()

        session_token, ttl = turnstile.create_session_token()
        response.set_cookie(
            key=TURNSTILE_SESSION_COOKIE,
            value=session_token,
            max_age=ttl,
            httponly=True,
            samesite="lax",
            secure=turnstile.should_use_secure_cookie(request),
            path="/",
        )
        return {"verified": True, "expires_in": ttl}

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(req: ChatRequest, request: Request, turnstile: TurnstileServiceDep) -> ChatResponse:
        turnstile.require_access(request, fallback_token=req.turnstile_token)
        if active_orchestrator is not None:
            return active_orchestrator.handle_chat(req)
        if active_harness is not None:
            return active_harness.run_single_agent(req, agent_name="advisor")
        return service.handle_chat_foundation(req)

    @app.post("/api/chat/stream")
    def chat_stream(
        req: ChatRequest,
        request: Request,
        turnstile: TurnstileServiceDep,
    ) -> StreamingResponse:
        """Stream real-time agent execution steps via Server-Sent Events (SSE)."""
        turnstile.require_access(request, fallback_token=req.turnstile_token)
        event_queue: "queue.Queue[Optional[tuple[str, dict[str, Any]]]]" = queue.Queue()

        def on_event(ev: dict[str, Any]) -> None:
            event_queue.put(("step", ev))

        def worker() -> None:
            try:
                if active_orchestrator is not None:
                    resp = active_orchestrator.handle_chat(req, event_callback=on_event)
                elif active_harness is not None:
                    resp = active_harness.run_single_agent(req, agent_name="advisor")
                else:
                    resp = service.handle_chat_foundation(req)
                event_queue.put(("final", resp.model_dump()))
            except Exception as exc:
                logger.exception("Chat stream worker failed")
                event_queue.put(("error", {"code": "STREAM_ERROR", "message": str(exc)}))
            finally:
                event_queue.put(None)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

        def event_gen() -> Iterator[str]:
            while True:
                item = event_queue.get()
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
        saved = repo.save_feedback(
            trace_id=req.trace_id,
            session_id=req.session_id,
            rating=req.rating,
            comment=req.comment,
        )
        return {"status": "ok", "feedback": saved}

    @app.get("/api/ops/metrics")
    def ops_metrics(days: int = Query(default=30, ge=1, le=365)) -> dict[str, Any]:
        return repo.get_ops_metrics(pricing=settings.pricing_map(), window_days=days)

    @app.post("/api/actions", response_model=ChatResponse)
    def actions(req: ActionRequest, request: Request, turnstile: TurnstileServiceDep) -> ChatResponse:
        turnstile.require_access(request)
        return service.handle_action(req)

    return app


app = create_app()
