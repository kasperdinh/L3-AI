from __future__ import annotations

import re
import time
import uuid
from typing import Any

from app.db.repository import CATEGORY_TO_GARMENT_GROUP, DomainError, SalesRepository
from app.models import (
    ActionRequest,
    ChatRequest,
    ChatResponse,
    Citation,
    ProductCard,
    UIAction,
)


def format_vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def _make_action(action_type: str, label: str, payload: dict[str, Any]) -> UIAction:
    return UIAction(
        id=f"act_{uuid.uuid4().hex[:8]}",
        type=action_type,  # type: ignore[arg-type]
        label=label,
        payload=payload,
    )


def _extract_measurements(text: str) -> dict[str, int | None]:
    low = text.lower()
    height_cm: int | None = None
    weight_kg: int | None = None
    chest_cm: int | None = None
    waist_cm: int | None = None
    hip_cm: int | None = None

    # 1m72 or 1.72m
    m = re.search(r"\b1\s*[m\.]\s*(\d{2})\b", low)
    if m:
        height_cm = 100 + int(m.group(1))
    else:
        m = re.search(r"\b(1[4-9]\d|200)\s*cm\b", low)
        if m:
            height_cm = int(m.group(1))

    m = re.search(r"\b(\d{2,3})\s*kg\b", low)
    if m:
        weight_kg = int(m.group(1))

    m = re.search(r"ngực\s*(\d{2,3})", low)
    if m:
        chest_cm = int(m.group(1))

    m = re.search(r"eo\s*(\d{2,3})", low)
    if m:
        waist_cm = int(m.group(1))

    m = re.search(r"mông\s*(\d{2,3})", low)
    if m:
        hip_cm = int(m.group(1))

    return {
        "height_cm": height_cm,
        "weight_kg": weight_kg,
        "chest_cm": chest_cm,
        "waist_cm": waist_cm,
        "hip_cm": hip_cm,
    }


def _extract_filters(text: str) -> dict[str, Any]:
    low = text.lower()
    filters: dict[str, Any] = {}

    if any(k in low for k in ["sơ mi", "shirt"]):
        filters["category"] = "shirt"
    elif any(k in low for k in ["áo thun", "t-shirt", "tshirt", "thun"]):
        filters["category"] = "tshirt"
    elif "polo" in low:
        filters["category"] = "polo"
    elif any(k in low for k in ["quần tây", "chinos", "kaki"]):
        filters["category"] = "trousers"
    elif "jeans" in low:
        filters["category"] = "jeans"
    elif "blazer" in low:
        filters["category"] = "blazer"
    elif any(k in low for k in ["áo khoác", "bomber", "gió"]):
        filters["category"] = "jacket"
    elif "short" in low:
        filters["category"] = "shorts"

    if any(k in low for k in ["nữ", "chị", "váy", "blouse"]):
        filters["gender"] = "female"
    elif any(k in low for k in ["nam", "anh"]):
        filters["gender"] = "male"

    for fit in ("slim", "regular", "oversize"):
        if fit in low:
            filters["fit"] = fit
            break

    for color in ("trắng", "đen", "xanh nhạt", "xanh navy", "xám", "be", "kem", "xanh rêu", "nâu", "xanh dương", "hồng"):
        if color in low:
            filters["color"] = color
            break

    for feat in ("ít nhăn", "chống nhăn", "thoáng khí", "co giãn", "linen", "bamboo", "nhanh khô", "chống nước", "mùa hè", "công sở", "du lịch"):
        if feat in low:
            filters["feature"] = feat
            break

    # Price like "500k", "500.000", "dưới 1 triệu"
    m = re.search(r"(\d+(?:\.\d+)?)\s*k\b", low)
    if m:
        filters["max_price_vnd"] = int(float(m.group(1)) * 1000)
    else:
        m = re.search(r"(\d+)\s*(?:tr|triệu)\b", low)
        if m:
            filters["max_price_vnd"] = int(m.group(1)) * 1_000_000
        else:
            m = re.search(r"(\d{3})[\.,](\d{3})", low)
            if m:
                filters["max_price_vnd"] = int(m.group(1) + m.group(2))

    return filters


class SalesService:
    """Core application service for Phase 1. Phase 2 replaces chat_stub with Harness/Agent."""

    def __init__(self, repo: SalesRepository) -> None:
        self.repo = repo

    def handle_action(self, req: ActionRequest) -> ChatResponse:
        trace_id = f"tr_{uuid.uuid4().hex[:10]}"
        started = time.perf_counter()
        events: list[dict[str, Any]] = [{"step": "action_received", "type": req.type, "payload": req.payload}]

        try:
            ui_actions: list[UIAction] = []
            product_cards: list[ProductCard] = []
            citations: list[Citation] = []
            order = None

            if req.type == "add_to_cart":
                sku_id = str(req.payload.get("sku_id", "")).strip()
                qty = int(req.payload.get("qty", 1))
                if not sku_id:
                    raise DomainError("MISSING_SKU_ID", "Thiếu sku_id khi thêm vào giỏ hàng.")
                cart_summary, state = self.repo.upsert_cart_item(req.session_id, sku_id, qty, additive=True)
                sku = self.repo.check_sku_stock(sku_id)
                reply = (
                    f"Đã thêm {qty} x {sku['product_name']} (Size {sku['size']}, màu {sku['color']}) vào giỏ hàng. "
                    f"Tạm tính hiện tại: {format_vnd(cart_summary.subtotal_vnd)}."
                )
                ui_actions = [
                    _make_action("proceed_to_checkout", "Tiến hành thanh toán", {}),
                ]

            elif req.type == "update_cart_item":
                sku_id = str(req.payload.get("sku_id", "")).strip()
                qty = int(req.payload.get("qty", 1))
                cart_summary, state = self.repo.upsert_cart_item(req.session_id, sku_id, qty, additive=False)
                reply = f"Đã cập nhật số lượng giỏ hàng. Tổng hiện tại: {format_vnd(cart_summary.total_vnd)}."
                if cart_summary.items:
                    ui_actions = [_make_action("proceed_to_checkout", "Tiến hành thanh toán", {})]

            elif req.type == "remove_cart_item":
                sku_id = str(req.payload.get("sku_id", "")).strip()
                cart_summary, state = self.repo.upsert_cart_item(req.session_id, sku_id, 0, additive=False)
                reply = "Đã xóa sản phẩm khỏi giỏ hàng."
                if cart_summary.items:
                    ui_actions = [_make_action("proceed_to_checkout", "Tiến hành thanh toán", {})]

            elif req.type == "apply_promo":
                code = str(req.payload.get("code", "")).strip()
                cart_summary, state = self.repo.apply_promo_code(req.session_id, code)
                reply = (
                    f"Đã áp dụng mã {cart_summary.promo_code}, giảm {format_vnd(cart_summary.discount_vnd)}. "
                    f"Tổng thanh toán: {format_vnd(cart_summary.total_vnd)}."
                )
                ui_actions = [_make_action("proceed_to_checkout", "Tiến hành thanh toán", {})]

            elif req.type == "view_size_chart":
                product_id = str(req.payload.get("product_id", "")).strip()
                product = self.repo.get_product(product_id)
                if not product:
                    raise DomainError("PRODUCT_NOT_FOUND", f"Không tìm thấy sản phẩm '{product_id}'.", 404)
                garment_group = CATEGORY_TO_GARMENT_GROUP.get(product.category, "top")
                gender = product.gender if product.gender in ("male", "female") else "male"
                chart = self.repo.get_size_chart(garment_group, gender)
                lines = [f"Bảng size cho {product.name} (form {product.fit}):"]
                for r in chart:
                    if garment_group == "top":
                        extra = f" | Ngực: {r['chest_min_cm']}–{r['chest_max_cm']}cm" if r["chest_min_cm"] else ""
                    else:
                        extra = f" | Eo: {r['waist_min_cm']}–{r['waist_max_cm']}cm, Mông: {r['hip_min_cm']}–{r['hip_max_cm']}cm"
                    lines.append(
                        f"- Size {r['size']}: Cao {r['height_min_cm']}–{r['height_max_cm']}cm | "
                        f"Nặng {r['weight_min_kg']}–{r['weight_max_kg']}kg{extra}"
                    )
                reply = "\n".join(lines)
                product_cards = [product]
                citations = [Citation(source="docs/size-guide.md", section=f"Bảng size {garment_group} ({gender})")]
                cart_summary, state = self.repo.get_cart(req.session_id)

            elif req.type == "proceed_to_checkout":
                cart_summary, state = self.repo.proceed_to_checkout(req.session_id)
                reply = (
                    f"Vui lòng kiểm tra lại đơn hàng:\n"
                    f"- Tạm tính: {format_vnd(cart_summary.subtotal_vnd)}\n"
                    f"- Giảm giá: -{format_vnd(cart_summary.discount_vnd)}\n"
                    f"- Phí vận chuyển (giả lập): {format_vnd(cart_summary.shipping_fee_vnd)}\n"
                    f"- Tổng thanh toán: {format_vnd(cart_summary.total_vnd)}\n\n"
                    f"Bấm Xác nhận thanh toán để hoàn tất đơn giả lập và trừ tồn kho."
                )
                ui_actions = [
                    _make_action(
                        "confirm_payment",
                        "Xác nhận thanh toán (giả lập)",
                        {"confirm_token": cart_summary.confirm_token},
                    )
                ]

            elif req.type == "confirm_payment":
                order, cart_summary, state = self.repo.confirm_and_create_order(
                    session_id=req.session_id,
                    confirm_token=req.payload.get("confirm_token"),
                    customer_name=req.payload.get("customer_name"),
                    customer_phone=req.payload.get("customer_phone"),
                    shipping_address=req.payload.get("shipping_address"),
                )
                reply = (
                    f"Thanh toán giả lập thành công! Mã đơn hàng của bạn là {order.order_id}.\n"
                    f"Tổng thanh toán: {format_vnd(order.total_vnd)} ({len(order.items)} sản phẩm). "
                    f"Tồn kho đã được cập nhật."
                )
                ui_actions = [
                    _make_action("lookup_order", f"Xem đơn {order.order_id}", {"order_id": order.order_id})
                ]

            elif req.type == "lookup_order":
                order_id = str(req.payload.get("order_id", "")).strip()
                order = self.repo.get_order(order_id)
                if not order:
                    raise DomainError("ORDER_NOT_FOUND", f"Không tìm thấy đơn hàng '{order_id}'.", 404)
                cart_summary, state = self.repo.get_cart(req.session_id)
                reply = (
                    f"Đơn hàng {order.order_id} — trạng thái: {order.status}.\n"
                    f"Tổng thanh toán: {format_vnd(order.total_vnd)} | Ngày tạo: {order.created_at}."
                )
            else:
                raise DomainError("UNSUPPORTED_ACTION", f"Hành động '{req.type}' không được hỗ trợ.")

            latency_ms = int((time.perf_counter() - started) * 1000)
            events.append({"step": "action_completed", "state": state, "latency_ms": latency_ms})
            resp = ChatResponse(
                session_id=req.session_id,
                trace_id=trace_id,
                reply=reply,
                state=state,
                citations=citations,
                product_cards=product_cards,
                cart_summary=cart_summary,
                ui_actions=ui_actions,
                order=order,
            )
            self.repo.save_trace(
                trace_id=trace_id,
                session_id=req.session_id,
                endpoint="/api/actions",
                request_data=req.model_dump(),
                response_data=resp.model_dump(),
                events=events,
                latency_ms=latency_ms,
            )
            return resp

        except DomainError as exc:
            latency_ms = int((time.perf_counter() - started) * 1000)
            cart_summary, state = self.repo.get_cart(req.session_id)
            events.append({"step": "domain_error", "code": exc.code, "message": exc.message})
            resp = ChatResponse(
                session_id=req.session_id,
                trace_id=trace_id,
                reply=f"[{exc.code}] {exc.message}",
                state=state,
                cart_summary=cart_summary,
                error={"code": exc.code, "message": exc.message},
            )
            self.repo.save_trace(
                trace_id=trace_id,
                session_id=req.session_id,
                endpoint="/api/actions",
                request_data=req.model_dump(),
                response_data=resp.model_dump(),
                events=events,
                latency_ms=latency_ms,
                error_code=exc.code,
            )
            return resp

    def handle_chat_foundation(self, req: ChatRequest) -> ChatResponse:
        """Deterministic Phase 1 chat handler (replaced by Agent Harness in Phase 2)."""
        trace_id = f"tr_{uuid.uuid4().hex[:10]}"
        started = time.perf_counter()
        low = req.message.lower()
        events: list[dict[str, Any]] = [{"step": "phase1_router", "message": req.message}]
        cart_summary, state = self.repo.get_cart(req.session_id)
        ui_actions: list[UIAction] = []
        product_cards: list[ProductCard] = []
        citations: list[Citation] = []
        order = None

        # Lookup order by ORD-...
        order_match = re.search(r"(ORD-\d{8}-[A-F0-9]{6})", req.message.upper())
        if order_match:
            order_id = order_match.group(1)
            order = self.repo.get_order(order_id)
            if order:
                reply = f"Đơn hàng {order.order_id} đang ở trạng thái {order.status}, tổng tiền {format_vnd(order.total_vnd)}."
            else:
                reply = f"Không tìm thấy đơn hàng {order_id} trên hệ thống."
        else:
            filters = _extract_filters(req.message)
            meas = _extract_measurements(req.message)
            events.append({"step": "extracted_filters", "filters": filters, "measurements": meas})

            products = self.repo.search_products(
                category=filters.get("category"),
                gender=filters.get("gender"),
                fit=filters.get("fit"),
                color=filters.get("color"),
                feature=filters.get("feature"),
                max_price_vnd=filters.get("max_price_vnd"),
                limit=4,
            )
            if not products and filters.get("category"):
                # Relax secondary filters once so user sees closest items
                products = self.repo.search_products(
                    category=filters.get("category"),
                    gender=filters.get("gender"),
                    max_price_vnd=filters.get("max_price_vnd"),
                    limit=4,
                )

            if products:
                size_note = ""
                if meas["height_cm"] or meas["weight_cm"] or meas["chest_cm"] or meas["waist_cm"]:
                    rec = self.repo.recommend_size(
                        product_id=products[0].product_id,
                        height_cm=meas["height_cm"],
                        weight_kg=meas["weight_kg"],
                        chest_cm=meas["chest_cm"],
                        waist_cm=meas["waist_cm"],
                        hip_cm=meas["hip_cm"],
                    )
                    if rec["recommended_size"]:
                        size_note = f" Dựa trên số đo, size gợi ý là {rec['recommended_size']} ({rec['reason']})."
                        for p in products:
                            p.recommended_size = rec["recommended_size"]
                            p.reason = f"Phù hợp tiêu chí ({p.fabric}, {', '.join(p.features[:2])})."
                        citations.append(Citation(source="docs/size-guide.md", section="Bảng size & quy tắc form dáng"))
                else:
                    for p in products:
                        p.reason = f"{p.fabric} · {', '.join(p.features[:3])}."

                product_cards = products
                reply = (
                    f"Mình tìm thấy {len(products)} sản phẩm phù hợp với yêu cầu của bạn.{size_note}\n"
                    f"Bạn có thể chọn màu, size và bấm Thêm vào giỏ ngay bên dưới từng thẻ sản phẩm."
                )
            elif any(k in low for k in ["đổi trả", "bảo hành", "giao hàng", "ship", "phí"]):
                reply = (
                    "Bạn có thể xem chi tiết chính sách trong tài liệu nội bộ. "
                    "(Trợ lý tra cứu RAG đầy đủ sẽ được kích hoạt ở Phase 3.)"
                )
                citations.append(Citation(source="docs/return-warranty-policy.md", section="1. Điều kiện đổi trả trong 14 ngày"))
            else:
                reply = (
                    "Mình chưa tìm thấy sản phẩm khớp hoàn toàn với yêu cầu. "
                    "Bạn thử nêu rõ loại trang phục (sơ mi, áo thun, polo, quần tây, jeans, áo khoác, blazer), "
                    "ngân sách và số đo (vd: *Nam 1m72 68kg cần sơ mi ít nhăn dưới 500k*)."
                )

        if cart_summary.items and state != "paid":
            ui_actions.append(_make_action("proceed_to_checkout", "Tiến hành thanh toán", {}))

        latency_ms = int((time.perf_counter() - started) * 1000)
        resp = ChatResponse(
            session_id=req.session_id,
            trace_id=trace_id,
            reply=reply,
            state=state,
            citations=citations,
            product_cards=product_cards,
            cart_summary=cart_summary,
            ui_actions=ui_actions,
            order=order,
        )
        self.repo.save_trace(
            trace_id=trace_id,
            session_id=req.session_id,
            endpoint="/api/chat",
            request_data=req.model_dump(),
            response_data=resp.model_dump(),
            events=events,
            latency_ms=latency_ms,
        )
        return resp
