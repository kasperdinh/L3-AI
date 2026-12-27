from __future__ import annotations

import uuid
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

CheckoutState = Literal["browse", "cart", "review", "confirm", "paid"]

ActionType = Literal[
    "add_to_cart",
    "update_cart_item",
    "remove_cart_item",
    "view_size_chart",
    "apply_promo",
    "proceed_to_checkout",
    "confirm_payment",
    "lookup_order",
]


class Citation(BaseModel):
    source: str
    section: str
    snippet: Optional[str] = None


class SkuInfo(BaseModel):
    sku_id: str
    size: str
    color: str
    stock: int


class ProductCard(BaseModel):
    product_id: str
    name: str
    category: str
    gender: str
    fit: str
    fabric: str
    features: list[str] = Field(default_factory=list)
    price_vnd: int
    recommended_size: Optional[str] = None
    available_colors: list[str] = Field(default_factory=list)
    skus: list[SkuInfo] = Field(default_factory=list)
    reason: Optional[str] = None


class CartItemView(BaseModel):
    sku_id: str
    product_id: str
    product_name: str
    size: str
    color: str
    unit_price_vnd: int
    qty: int
    line_total_vnd: int
    stock: int


class CartSummary(BaseModel):
    items: list[CartItemView] = Field(default_factory=list)
    subtotal_vnd: int = 0
    promo_code: Optional[str] = None
    discount_vnd: int = 0
    shipping_fee_vnd: int = 0
    total_vnd: int = 0
    confirm_token: Optional[str] = None


class OrderItemView(BaseModel):
    sku_id: str
    product_id: str
    product_name: str
    size: str
    color: str
    unit_price_vnd: int
    qty: int
    line_total_vnd: int


class OrderView(BaseModel):
    order_id: str
    session_id: str
    status: str
    subtotal_vnd: int
    discount_vnd: int
    shipping_fee_vnd: int
    total_vnd: int
    promo_code: Optional[str] = None
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    shipping_address: Optional[str] = None
    created_at: str
    items: list[OrderItemView] = Field(default_factory=list)


class UIAction(BaseModel):
    id: str
    type: ActionType
    label: str
    payload: dict[str, Any] = Field(default_factory=dict)


def make_ui_action(action_type: str, label: str, payload: dict[str, Any]) -> UIAction:
    return UIAction(
        id=f"act_{uuid.uuid4().hex[:8]}",
        type=action_type,  # type: ignore[arg-type]
        label=label,
        payload=payload,
    )


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, max_length=2000)
    turnstile_token: Optional[str] = Field(default=None, max_length=4096)


class ActionRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)
    type: ActionType
    payload: dict[str, Any] = Field(default_factory=dict)


class FeedbackRequest(BaseModel):
    trace_id: str = Field(..., min_length=1, max_length=100)
    session_id: str = Field(..., min_length=1, max_length=100)
    rating: Literal["up", "down"]
    comment: Optional[str] = Field(default=None, max_length=500)


class ChatResponse(BaseModel):
    session_id: str
    trace_id: str
    reply: str
    state: CheckoutState = "browse"
    citations: list[Citation] = Field(default_factory=list)
    product_cards: list[ProductCard] = Field(default_factory=list)
    cart_summary: Optional[CartSummary] = None
    ui_actions: list[UIAction] = Field(default_factory=list)
    order: Optional[OrderView] = None
    error: Optional[dict[str, str]] = None
