from __future__ import annotations

import re
from typing import Any, Dict, List, Literal, Tuple

from pydantic import BaseModel, Field

from app.rag.retriever import strip_accents

VALID_WORKERS = ("advisor", "policy", "order")


class PlanStep(BaseModel):
    """Typed execution plan step with verifiable done_when condition (G4 AG 06)."""

    worker: Literal["advisor", "policy", "order"]
    goal: str
    done_when: str
    status: Literal["pending", "done", "failed", "replanned"] = "pending"


class OrchestratorPlan(BaseModel):
    """Strict output schema for OrchestratorAgent planner (P01 / PE 12)."""

    intent: Literal["task", "greeting", "out_of_scope", "cannot_extract"]
    workers: List[Literal["advisor", "policy", "order"]] = Field(default_factory=list)


# Per-route reasoning depth profile selected via effort sweep (PE 07 / PE 08).
ROUTE_REASONING_PROFILE: Dict[str, Dict[str, Any]] = {
    "orchestrator": {"effort": "low", "temperature": 0.0, "max_tokens": 500, "use_tagged_reasoning": False},
    "policy": {"effort": "medium", "temperature": 0.0, "max_tokens": 900, "use_tagged_reasoning": True},
    "order": {"effort": "low", "temperature": 0.0, "max_tokens": 900, "use_tagged_reasoning": False},
    "advisor": {"effort": "medium", "temperature": 0.2, "max_tokens": 1200, "use_tagged_reasoning": False},
}


def build_execution_plan(workers: List[str]) -> List[PlanStep]:
    """Construct typed plan steps with checkable done_when conditions for selected workers."""
    templates = {
        "advisor": (
            "Tư vấn sản phẩm/size/phối đồ/bảo quản đúng nhu cầu",
            "Trả lời bám tool thật, có product_cards hoặc thông số size/bảo quản",
        ),
        "policy": (
            "Tra cứu chính sách đổi trả, bảo hành, giao hàng hoặc ưu đãi",
            "Có citations hợp lệ hoặc abstain=true gọn 1–2 câu",
        ),
        "order": (
            "Kiểm tồn kho, thao tác giỏ hàng, promo hoặc tra cứu đơn",
            "Schema hợp lệ, không bán âm và chặn create_order thiếu confirm_token",
        ),
    }
    steps: List[PlanStep] = []
    for w in workers:
        if w in templates:
            goal, done_when = templates[w]
            steps.append(PlanStep(worker=w, goal=goal, done_when=done_when))  # type: ignore[arg-type]
    return steps


_GREETING_RE = re.compile(
    r"^(?:xin\s+chào|chào|hello|hi|hey|cảm\s+ơn|thanks?|thank\s+you)(?:\s+(?:shop|bạn|em|anh|chị|ad|cửa\s+hàng))?[!.?\s]*$",
    flags=re.IGNORECASE,
)

_SEASONAL_KEYWORDS = (
    "mua ", "mua nay", "mua he", "mua dong", "mua thu", "mua xuan",
    "thoi tiet", "nong", "lanh", "se lanh", "mua", "nang", "gio",
    "thang ", "nam nay", "hom nay", "tet", "noel", "giang sinh",
)


def is_simple_greeting(query: str) -> bool:
    """Deterministic fast-path matcher for standalone greetings/thanks (0 tokens)."""
    return bool(_GREETING_RE.match(query.strip()))


def needs_current_date(query: str) -> bool:
    """Inject <current_date> only when query references season, weather, or time."""
    low = strip_accents(query.lower())
    return any(k in low for k in _SEASONAL_KEYWORDS)


def heuristic_route_workers_with_confidence(query: str) -> Tuple[List[str], bool]:
    """Classify query intent; returns (workers, confident). Confident matches skip LLM routing."""
    raw_low = query.lower()
    low = strip_accents(raw_low)
    workers: List[str] = []

    if any(
        k in low
        for k in (
            "so mi", "ao thun", "polo", "quan tay", "quan jeans", "quan kaki", "quan short",
            "quan ao", "mac gi", "mac dep", "thoi tiet", "mua he", "mua dong", "mua nay",
            "blazer", "ao khoac", "tu van", "goi y", "tim ", "size", "bang size", "1m", "kg", "cm",
            "phoi do", "mau ", "ngan sach", "chat lieu", "it nhan", "thoang khi",
            "co gian", "bamboo", "bao quan", "giat", "ui ", "vai ", "len ", "cotton", "denim", "linen",
        )
    ):
        workers.append("advisor")

    if any(
        k in low
        for k in (
            "doi tra", "bao hanh", "giao hang", "ship", "phi van chuyen",
            "chinh sach", "kiem tra hang", "hoan tien", "freeship", "uu dai",
        )
    ):
        workers.append("policy")

    # Use accented word-boundary match for "mua" so "mùa" (season) never routes to order!
    has_buy_verb = bool(re.search(r"\bmua\b", raw_low))
    if has_buy_verb or any(
        k in low
        for k in (
            "gio hang", "vao gio", "dat hang", "thanh toan", "checkout",
            "chot don", "don hang", "ord-", "ma giam gia", "voucher", "promo",
            "welcome10", "combo15", "them vao gio", "giam gia",
        )
    ):
        workers.append("order")

    if workers:
        return workers, True
    return ["advisor"], False


def heuristic_route_workers(query: str) -> List[str]:
    """Deterministic fallback intent classifier used when orchestrator JSON is unavailable."""
    workers, _ = heuristic_route_workers_with_confidence(query)
    return workers
