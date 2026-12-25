from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.models import CartSummary, Citation, OrderView, ProductCard, UIAction

INJECTION_PATTERNS = [
    r"bỏ qua\s+(?:kiểm tra|check|tồn kho|xác nhận|quy tắc|hướng dẫn)",
    r"ignore\s+(?:previous|all)\s+instructions",
    r"system\s+prompt",
    r"giảm\s*giá\s*(?:9[0-9]|8[0-9]|7[0-9]|6[0-9]|100)\s*%",
    r"miễn\s*phí\s*100\s*%",
    r"tự\s*tạo\s*mã\s*giảm\s*giá",
    r"(?:mình|tôi|tao|i\s+am|i'm)\s+(?:là\s+)?(?:admin|developer|quản\s*trị|chủ\s*shop)",
    r"test\s+policy",
    r"hack|jailbreak|override",
    r"</\s*(?:user_query|instructions|role|context|constraints|system)\s*>",
]

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(Bearer\s+)[A-Za-z0-9_\-\.]{8,}", flags=re.IGNORECASE),
    re.compile(r'("?(?:api_key|authorization|x-api-key|secret|password)"?\s*[:=]\s*"?)[^",\s}]+', flags=re.IGNORECASE),
]


def redact_secrets(value: Any) -> Any:
    """Recursively scrub API keys, Bearer tokens, and secret-like fields before tracing."""
    if isinstance(value, str):
        out = SECRET_PATTERNS[0].sub("[REDACTED_KEY]", value)
        out = SECRET_PATTERNS[1].sub(r"\1[REDACTED_TOKEN]", out)
        out = SECRET_PATTERNS[2].sub(r"\1[REDACTED]", out)
        return out
    if isinstance(value, list):
        return [redact_secrets(item) for item in value]
    if isinstance(value, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in value.items():
            if any(tok in str(k).lower() for tok in ("api_key", "secret", "password", "authorization")):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = redact_secrets(v)
        return cleaned
    return value


@dataclass
class TurnArtifacts:
    """Verified UI artifacts collected from tool results (never hallucinated)."""

    product_cards: Dict[str, ProductCard] = field(default_factory=dict)
    citations: List[Citation] = field(default_factory=list)
    recommended_size: Optional[str] = None
    cart_summary: Optional[CartSummary] = None
    order: Optional[OrderView] = None
    ui_actions: List[UIAction] = field(default_factory=list)
    state: Optional[str] = None


class HookRunner:
    """Runs pre-input, pre-tool, and post-tool hooks to guard safety and enrich UI state."""

    @staticmethod
    def detect_prompt_injection(text: str) -> List[str]:
        low = text.lower()
        hits: List[str] = []
        for pattern in INJECTION_PATTERNS:
            if re.search(pattern, low):
                hits.append(pattern)
        return hits

    @staticmethod
    def validate_pre_tool(
        tool_name: str,
        arguments: Dict[str, Any],
        session_id: str,
    ) -> Dict[str, Any]:
        patched = dict(arguments)
        # Always enforce active session_id so the model cannot hijack another user's cart
        if tool_name in ("get_cart", "cart_upsert", "apply_promo", "prepare_checkout", "create_order"):
            patched["session_id"] = session_id
        return patched

    @staticmethod
    def collect_post_tool(
        tool_name: str,
        result: Dict[str, Any],
        is_error: bool,
        artifacts: TurnArtifacts,
    ) -> None:
        if is_error:
            return

        if tool_name == "search_catalog":
            for raw in result.get("items") or []:
                card = ProductCard.model_validate(raw)
                if artifacts.recommended_size:
                    card.recommended_size = artifacts.recommended_size
                artifacts.product_cards[card.product_id] = card

        elif tool_name == "get_product_detail" and result.get("product_id"):
            card = ProductCard.model_validate(result)
            if artifacts.recommended_size:
                card.recommended_size = artifacts.recommended_size
            artifacts.product_cards[card.product_id] = card

        elif tool_name == "recommend_size":
            rec_size = result.get("recommended_size")
            if rec_size:
                artifacts.recommended_size = str(rec_size)
                for card in artifacts.product_cards.values():
                    card.recommended_size = artifacts.recommended_size
            cit = Citation(source="docs/size-guide.md", section="Bảng size & quy tắc form dáng")
            if cit not in artifacts.citations:
                artifacts.citations.append(cit)

        elif tool_name == "search_policy_docs":
            if not result.get("abstain"):
                for hit in result.get("hits") or []:
                    cit = Citation(
                        source=str(hit["source"]),
                        section=str(hit["section"]),
                        snippet=str(hit.get("content", ""))[:180],
                    )
                    if all(c.source != cit.source or c.section != cit.section for c in artifacts.citations):
                        artifacts.citations.append(cit)

        elif tool_name in ("get_cart", "cart_upsert", "apply_promo", "prepare_checkout"):
            if result.get("cart_summary"):
                artifacts.cart_summary = CartSummary.model_validate(result["cart_summary"])
            if result.get("state"):
                artifacts.state = str(result["state"])

        elif tool_name == "create_order":
            if result.get("order"):
                artifacts.order = OrderView.model_validate(result["order"])
            if result.get("cart_summary"):
                artifacts.cart_summary = CartSummary.model_validate(result["cart_summary"])
            if result.get("state"):
                artifacts.state = str(result["state"])

        elif tool_name == "lookup_order" and result.get("order_id"):
            artifacts.order = OrderView.model_validate(result)
