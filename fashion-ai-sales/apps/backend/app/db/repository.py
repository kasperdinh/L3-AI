from __future__ import annotations

import json
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.db.seed import DEFAULT_DB_PATH, seed_database
from app.models import (
    CartItemView,
    CartSummary,
    CheckoutState,
    OrderItemView,
    OrderView,
    ProductCard,
    SkuInfo,
)

SHIPPING_FEE_VND = 30000
FREE_SHIPPING_THRESHOLD_VND = 500000

CATEGORY_TO_GARMENT_GROUP = {
    "shirt": "top",
    "tshirt": "top",
    "polo": "top",
    "jacket": "top",
    "blazer": "top",
    "trousers": "bottom",
    "jeans": "bottom",
    "shorts": "bottom",
}


class DomainError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def compute_shipping_fee(discounted_subtotal_vnd: int) -> int:
    if discounted_subtotal_vnd <= 0:
        return 0
    if discounted_subtotal_vnd >= FREE_SHIPPING_THRESHOLD_VND:
        return 0
    return SHIPPING_FEE_VND


def compute_discount(
    subtotal_vnd: int,
    promo_row: sqlite3.Row | dict[str, Any] | None,
) -> int:
    if not promo_row or subtotal_vnd <= 0:
        return 0
    min_order = int(promo_row["min_order_vnd"])
    if subtotal_vnd < min_order:
        return 0
    pct = int(promo_row["discount_percent"])
    max_disc = int(promo_row["max_discount_vnd"])
    raw = (subtotal_vnd * pct) // 100
    return min(raw, max_disc)


def recommend_size_from_rows(
    rows: list[sqlite3.Row | dict[str, Any]],
    garment_group: str,
    fit: str,
    height_cm: int | None = None,
    weight_kg: int | None = None,
    chest_cm: int | None = None,
    waist_cm: int | None = None,
    hip_cm: int | None = None,
    prefer_loose: bool = False,
) -> dict[str, Any]:
    """Deterministic size recommendation based on size_charts and fit rules."""
    if not rows:
        return {
            "status": "no_chart",
            "recommended_size": None,
            "alternative_size": None,
            "missing_fields": [],
            "reason": "Không tìm thấy bảng size phù hợp.",
        }

    missing: list[str] = []
    has_primary_top = chest_cm is not None
    has_primary_bottom = waist_cm is not None or hip_cm is not None
    has_basic = height_cm is not None and weight_kg is not None

    if garment_group == "top" and not (has_basic or has_primary_top):
        if height_cm is None:
            missing.append("height_cm")
        if weight_kg is None:
            missing.append("weight_kg")
        return {
            "status": "need_info",
            "recommended_size": None,
            "alternative_size": None,
            "missing_fields": missing,
            "reason": "Cần thêm chiều cao và cân nặng (hoặc vòng ngực) để tư vấn size áo chính xác.",
        }

    if garment_group == "bottom" and not (has_basic or has_primary_bottom):
        if height_cm is None:
            missing.append("height_cm")
        if weight_kg is None:
            missing.append("weight_kg")
        return {
            "status": "need_info",
            "recommended_size": None,
            "alternative_size": None,
            "missing_fields": missing,
            "reason": "Cần thêm chiều cao và cân nặng (hoặc vòng eo/mông) để tư vấn size quần chính xác.",
        }

    scored: list[tuple[float, int, str]] = []
    borderline = False

    def _range_distance(val: int, lo: int, hi: int) -> float:
        if lo <= val <= hi:
            return 0.0
        return float(min(abs(val - lo), abs(val - hi)))

    def _is_upper_edge(val: int, lo: int, hi: int) -> bool:
        return lo <= val <= hi and (hi - val) <= 1

    for idx, row in enumerate(rows):
        score = 0.0
        if height_cm is not None:
            score += _range_distance(height_cm, int(row["height_min_cm"]), int(row["height_max_cm"])) * 0.8
        if weight_kg is not None:
            score += _range_distance(weight_kg, int(row["weight_min_kg"]), int(row["weight_max_kg"])) * 1.4
        if garment_group == "top" and chest_cm is not None and row["chest_min_cm"] is not None:
            # Primary measurement weighted highest per docs/size-guide.md
            score += _range_distance(chest_cm, int(row["chest_min_cm"]), int(row["chest_max_cm"])) * 2.5
        if garment_group == "bottom":
            if waist_cm is not None and row["waist_min_cm"] is not None:
                score += _range_distance(waist_cm, int(row["waist_min_cm"]), int(row["waist_max_cm"])) * 2.5
            if hip_cm is not None and row["hip_min_cm"] is not None:
                score += _range_distance(hip_cm, int(row["hip_min_cm"]), int(row["hip_max_cm"])) * 2.0
        scored.append((score, idx, str(row["size"])))

    scored.sort(key=lambda x: (x[0], x[1]))
    best_score, best_idx, best_size = scored[0]
    chosen_idx = best_idx
    reasons: list[str] = []

    best_row = rows[best_idx]
    near_upper = False
    if weight_kg is not None and _is_upper_edge(weight_kg, int(best_row["weight_min_kg"]), int(best_row["weight_max_kg"])):
        near_upper = True
    if garment_group == "top" and chest_cm is not None and best_row["chest_min_cm"] is not None:
        if _is_upper_edge(chest_cm, int(best_row["chest_min_cm"]), int(best_row["chest_max_cm"])):
            near_upper = True
    if garment_group == "bottom" and waist_cm is not None and best_row["waist_min_cm"] is not None:
        if _is_upper_edge(waist_cm, int(best_row["waist_min_cm"]), int(best_row["waist_max_cm"])):
            near_upper = True

    if len(scored) > 1 and (scored[1][0] - best_score) <= 2.5:
        borderline = True

    if fit == "slim" and (near_upper or prefer_loose) and best_idx + 1 < len(rows):
        chosen_idx = best_idx + 1
        reasons.append(f"Form slim fit ôm sát và số đo sát biên trên, ưu tiên tăng từ {best_size} lên {rows[chosen_idx]['size']}.")
    elif fit == "oversize" and not prefer_loose and best_idx > 0 and best_score == 0.0:
        reasons.append(f"Form oversize rộng sẵn; chọn {best_size} đúng form hoặc {rows[best_idx - 1]['size']} nếu muốn gọn hơn.")
    elif prefer_loose and best_idx + 1 < len(rows):
        chosen_idx = best_idx + 1
        reasons.append(f"Ưu tiên mặc thoải mái nên tăng 1 size lên {rows[chosen_idx]['size']}.")
    else:
        reasons.append(f"Khớp nhất với bảng size {garment_group} ({best_size}).")

    chosen_size = str(rows[chosen_idx]["size"])
    alt_size: str | None = None
    if borderline:
        other_size = scored[1][2] if scored[1][2] != chosen_size else best_size
        if other_size != chosen_size:
            alt_size = other_size
            reasons.append(f"Số đo nằm sát biên giữa {chosen_size} và {other_size}.")

    return {
        "status": "ok",
        "recommended_size": chosen_size,
        "alternative_size": alt_size,
        "borderline": borderline,
        "missing_fields": [],
        "reason": " ".join(reasons),
    }


class SalesRepository:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            seed_database(self.db_path)
        # Ensure newly added tables exist on both fresh and pre-existing SQLite databases
        with self._connect(transactional=True) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS session_states (
                    session_id TEXT PRIMARY KEY,
                    history_json TEXT NOT NULL DEFAULT '[]',
                    products_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_memories (
                    scope_id TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'chat',
                    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (scope_id, key)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    rating TEXT NOT NULL CHECK (rating IN ('up', 'down')),
                    comment TEXT,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )

    @contextmanager
    def _connect(self, transactional: bool = False) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if transactional:
            conn.execute("BEGIN IMMEDIATE;")
        try:
            yield conn
            if transactional:
                conn.commit()
        except Exception:
            if transactional:
                conn.rollback()
            raise
        finally:
            conn.close()

    def _build_product_card(
        self,
        conn: sqlite3.Connection,
        row: sqlite3.Row,
        recommended_size: str | None = None,
        reason: str | None = None,
    ) -> ProductCard:
        sku_rows = conn.execute(
            """
            SELECT sku_id, size, color, stock
            FROM product_skus
            WHERE product_id = ?
            ORDER BY CASE size
                WHEN 'S' THEN 1 WHEN 'M' THEN 2 WHEN 'L' THEN 3 WHEN 'XL' THEN 4 WHEN 'XXL' THEN 5 ELSE 6
            END, color
            """,
            (row["id"],),
        ).fetchall()
        skus = [SkuInfo(**dict(s)) for s in sku_rows]
        colors = list(dict.fromkeys(s.color for s in skus))
        return ProductCard(
            product_id=row["id"],
            name=row["name"],
            category=row["category"],
            gender=row["gender"],
            fit=row["fit"],
            fabric=row["fabric"],
            features=json.loads(row["features_json"]),
            price_vnd=int(row["price_vnd"]),
            recommended_size=recommended_size,
            available_colors=colors,
            skus=skus,
            reason=reason,
        )

    def search_products(
        self,
        q: str | None = None,
        category: str | None = None,
        gender: str | None = None,
        fit: str | None = None,
        color: str | None = None,
        feature: str | None = None,
        max_price_vnd: int | None = None,
        limit: int = 12,
    ) -> list[ProductCard]:
        clauses = ["p.is_active = 1"]
        params: list[Any] = []

        if category:
            clauses.append("p.category = ?")
            params.append(category.lower().strip())
        if gender:
            g = gender.lower().strip()
            if g in ("male", "female"):
                clauses.append("(p.gender = ? OR p.gender = 'unisex')")
                params.append(g)
            else:
                clauses.append("p.gender = ?")
                params.append(g)
        if fit:
            clauses.append("p.fit = ?")
            params.append(fit.lower().strip())
        if max_price_vnd is not None:
            clauses.append("p.price_vnd <= ?")
            params.append(int(max_price_vnd))
        if color:
            clauses.append(
                "EXISTS (SELECT 1 FROM product_skus ps WHERE ps.product_id = p.id AND LOWER(ps.color) LIKE ?)"
            )
            params.append(f"%{color.lower().strip()}%")
        if feature:
            clauses.append("(LOWER(p.features_json) LIKE ? OR LOWER(p.fabric) LIKE ?)")
            term = f"%{feature.lower().strip()}%"
            params.extend([term, term])
        if q:
            term = f"%{q.lower().strip()}%"
            clauses.append(
                "(LOWER(p.name) LIKE ? OR LOWER(p.description) LIKE ? OR LOWER(p.fabric) LIKE ? OR LOWER(p.features_json) LIKE ?)"
            )
            params.extend([term, term, term, term])

        sql = f"""
            SELECT p.*
            FROM products p
            WHERE {' AND '.join(clauses)}
            ORDER BY p.price_vnd ASC, p.name ASC
            LIMIT ?
        """
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._build_product_card(conn, r) for r in rows]

    def get_product(self, product_id: str) -> ProductCard | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM products WHERE id = ? AND is_active = 1",
                (product_id,),
            ).fetchone()
            if not row:
                return None
            return self._build_product_card(conn, row)

    def get_product_description(self, product_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM products WHERE id = ? AND is_active = 1",
                (product_id,),
            ).fetchone()
            if not row:
                return None
            card = self._build_product_card(conn, row)
            data = card.model_dump()
            data["description"] = row["description"]
            data["care_note"] = row["care_note"]
            return data

    def get_size_chart(self, garment_group: str, gender: str) -> list[dict[str, Any]]:
        g = "male" if gender not in ("male", "female") else gender
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM size_charts
                WHERE garment_group = ? AND gender = ?
                ORDER BY CASE size
                    WHEN 'S' THEN 1 WHEN 'M' THEN 2 WHEN 'L' THEN 3 WHEN 'XL' THEN 4 WHEN 'XXL' THEN 5 ELSE 6
                END
                """,
                (garment_group, g),
            ).fetchall()
            return [dict(r) for r in rows]

    def recommend_size(
        self,
        product_id: str | None = None,
        category: str | None = None,
        gender: str = "male",
        fit: str = "regular",
        height_cm: int | None = None,
        weight_kg: int | None = None,
        chest_cm: int | None = None,
        waist_cm: int | None = None,
        hip_cm: int | None = None,
        prefer_loose: bool = False,
    ) -> dict[str, Any]:
        if product_id:
            p = self.get_product(product_id)
            if not p:
                raise DomainError("PRODUCT_NOT_FOUND", f"Không tìm thấy sản phẩm '{product_id}'.", 404)
            category = p.category
            fit = p.fit
            if p.gender in ("male", "female"):
                gender = p.gender

        garment_group = CATEGORY_TO_GARMENT_GROUP.get((category or "shirt").lower(), "top")
        chart_rows = self.get_size_chart(garment_group, gender)
        result = recommend_size_from_rows(
            chart_rows,
            garment_group=garment_group,
            fit=fit,
            height_cm=height_cm,
            weight_kg=weight_kg,
            chest_cm=chest_cm,
            waist_cm=waist_cm,
            hip_cm=hip_cm,
            prefer_loose=prefer_loose,
        )
        result["garment_group"] = garment_group
        result["gender"] = gender if gender in ("male", "female") else "male"
        result["fit"] = fit
        result["size_chart"] = chart_rows
        return result

    def check_sku_stock(self, sku_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT ps.sku_id, ps.product_id, ps.size, ps.color, ps.stock,
                       p.name AS product_name, p.price_vnd
                FROM product_skus ps
                JOIN products p ON p.id = ps.product_id
                WHERE ps.sku_id = ?
                """,
                (sku_id,),
            ).fetchone()
            if not row:
                raise DomainError("SKU_NOT_FOUND", f"Không tìm thấy SKU '{sku_id}'.", 404)
            return dict(row)

    def _ensure_cart(self, conn: sqlite3.Connection, session_id: str) -> sqlite3.Row:
        conn.execute(
            "INSERT OR IGNORE INTO carts (session_id, state) VALUES (?, 'browse')",
            (session_id,),
        )
        return conn.execute(
            "SELECT * FROM carts WHERE session_id = ?",
            (session_id,),
        ).fetchone()

    def _build_cart_summary(self, conn: sqlite3.Connection, session_id: str) -> tuple[CartSummary, CheckoutState]:
        cart = self._ensure_cart(conn, session_id)
        rows = conn.execute(
            """
            SELECT ci.sku_id, ci.qty, ps.product_id, ps.size, ps.color, ps.stock,
                   p.name AS product_name, p.price_vnd
            FROM cart_items ci
            JOIN product_skus ps ON ps.sku_id = ci.sku_id
            JOIN products p ON p.id = ps.product_id
            WHERE ci.session_id = ?
            ORDER BY p.name ASC, ps.size ASC
            """,
            (session_id,),
        ).fetchall()

        items: list[CartItemView] = []
        subtotal = 0
        for r in rows:
            line_total = int(r["price_vnd"]) * int(r["qty"])
            subtotal += line_total
            items.append(
                CartItemView(
                    sku_id=r["sku_id"],
                    product_id=r["product_id"],
                    product_name=r["product_name"],
                    size=r["size"],
                    color=r["color"],
                    unit_price_vnd=int(r["price_vnd"]),
                    qty=int(r["qty"]),
                    line_total_vnd=line_total,
                    stock=int(r["stock"]),
                )
            )

        promo_code = cart["promo_code"]
        discount = 0
        if promo_code:
            promo_row = conn.execute(
                "SELECT * FROM promo_codes WHERE code = ? AND is_active = 1",
                (promo_code,),
            ).fetchone()
            discount = compute_discount(subtotal, promo_row)
            if discount == 0:
                promo_code = None

        discounted = max(subtotal - discount, 0)
        shipping = compute_shipping_fee(discounted)
        total = discounted + shipping

        return (
            CartSummary(
                items=items,
                subtotal_vnd=subtotal,
                promo_code=promo_code,
                discount_vnd=discount,
                shipping_fee_vnd=shipping,
                total_vnd=total,
                confirm_token=cart["confirm_token"],
            ),
            cart["state"],
        )

    def get_cart(self, session_id: str) -> tuple[CartSummary, CheckoutState]:
        with self._connect() as conn:
            return self._build_cart_summary(conn, session_id)

    def upsert_cart_item(
        self,
        session_id: str,
        sku_id: str,
        qty: int,
        additive: bool = False,
    ) -> tuple[CartSummary, CheckoutState]:
        if qty < 0:
            raise DomainError("INVALID_QTY", "Số lượng sản phẩm phải >= 0.")

        with self._connect(transactional=True) as conn:
            sku = conn.execute(
                "SELECT sku_id, stock FROM product_skus WHERE sku_id = ?",
                (sku_id,),
            ).fetchone()
            if not sku:
                raise DomainError("SKU_NOT_FOUND", f"Không tìm thấy SKU '{sku_id}'.", 404)

            self._ensure_cart(conn, session_id)
            existing = conn.execute(
                "SELECT qty FROM cart_items WHERE session_id = ? AND sku_id = ?",
                (session_id, sku_id),
            ).fetchone()

            new_qty = (int(existing["qty"]) + qty) if (additive and existing) else qty

            if new_qty == 0:
                conn.execute(
                    "DELETE FROM cart_items WHERE session_id = ? AND sku_id = ?",
                    (session_id, sku_id),
                )
            else:
                if int(sku["stock"]) <= 0:
                    raise DomainError(
                        "OUT_OF_STOCK",
                        f"Biến thể {sku_id} hiện đã hết hàng.",
                        409,
                    )
                if new_qty > int(sku["stock"]):
                    raise DomainError(
                        "INSUFFICIENT_STOCK",
                        f"Biến thể {sku_id} chỉ còn {sku['stock']} sản phẩm trong kho.",
                        409,
                    )
                conn.execute(
                    """
                    INSERT INTO cart_items (session_id, sku_id, qty)
                    VALUES (?, ?, ?)
                    ON CONFLICT(session_id, sku_id) DO UPDATE SET qty = excluded.qty
                    """,
                    (session_id, sku_id, new_qty),
                )

            item_count = conn.execute(
                "SELECT COUNT(*) FROM cart_items WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0]
            new_state = "cart" if item_count > 0 else "browse"
            conn.execute(
                """
                UPDATE carts
                SET state = ?, confirm_token = NULL, updated_at = datetime('now')
                WHERE session_id = ?
                """,
                (new_state, session_id),
            )
            return self._build_cart_summary(conn, session_id)

    def apply_promo_code(self, session_id: str, code: str) -> tuple[CartSummary, CheckoutState]:
        normalized = code.strip().upper()
        with self._connect(transactional=True) as conn:
            self._ensure_cart(conn, session_id)
            promo_row = conn.execute(
                "SELECT * FROM promo_codes WHERE code = ? AND is_active = 1",
                (normalized,),
            ).fetchone()
            if not promo_row:
                raise DomainError("PROMO_NOT_FOUND", f"Mã giảm giá '{normalized}' không tồn tại hoặc đã hết hạn.", 404)

            summary, _ = self._build_cart_summary(conn, session_id)
            if summary.subtotal_vnd < int(promo_row["min_order_vnd"]):
                min_order = f"{int(promo_row['min_order_vnd']):,}".replace(",", ".")
                raise DomainError(
                    "PROMO_MIN_ORDER",
                    f"Mã {normalized} chỉ áp dụng cho đơn từ {min_order}đ trở lên.",
                    400,
                )

            conn.execute(
                """
                UPDATE carts
                SET promo_code = ?, confirm_token = NULL, updated_at = datetime('now')
                WHERE session_id = ?
                """,
                (normalized, session_id),
            )
            return self._build_cart_summary(conn, session_id)

    def proceed_to_checkout(self, session_id: str) -> tuple[CartSummary, CheckoutState]:
        with self._connect(transactional=True) as conn:
            summary, _ = self._build_cart_summary(conn, session_id)
            if not summary.items:
                raise DomainError("EMPTY_CART", "Giỏ hàng đang trống, vui lòng chọn sản phẩm trước khi thanh toán.", 400)

            # Verify live stock before issuing confirmation token
            for item in summary.items:
                if item.qty > item.stock:
                    raise DomainError(
                        "INSUFFICIENT_STOCK",
                        f"{item.product_name} ({item.size}/{item.color}) chỉ còn {item.stock} sản phẩm.",
                        409,
                    )

            token = f"cfm_{secrets.token_urlsafe(12)}"
            conn.execute(
                """
                UPDATE carts
                SET state = 'confirm', confirm_token = ?, updated_at = datetime('now')
                WHERE session_id = ?
                """,
                (token, session_id),
            )
            return self._build_cart_summary(conn, session_id)

    def confirm_and_create_order(
        self,
        session_id: str,
        confirm_token: str | None,
        customer_name: str | None = None,
        customer_phone: str | None = None,
        shipping_address: str | None = None,
    ) -> tuple[OrderView, CartSummary, CheckoutState]:
        if not confirm_token:
            raise DomainError(
                "CONFIRM_REQUIRED",
                "Cần xác nhận thanh toán bằng confirm_token trước khi tạo đơn hàng.",
                403,
            )

        with self._connect(transactional=True) as conn:
            cart = self._ensure_cart(conn, session_id)
            if cart["state"] != "confirm" or not cart["confirm_token"]:
                raise DomainError(
                    "INVALID_CHECKOUT_STATE",
                    "Phiên chưa ở bước xác nhận thanh toán. Vui lòng bấm 'Tiến hành thanh toán' trước.",
                    409,
                )
            if not secrets.compare_digest(str(cart["confirm_token"]), str(confirm_token)):
                raise DomainError(
                    "INVALID_CONFIRM_TOKEN",
                    "Mã xác nhận thanh toán không hợp lệ hoặc đã hết hạn.",
                    403,
                )

            summary, _ = self._build_cart_summary(conn, session_id)
            if not summary.items:
                raise DomainError("EMPTY_CART", "Giỏ hàng đang trống.", 400)

            # Check and atomically decrement stock
            for item in summary.items:
                cursor = conn.execute(
                    """
                    UPDATE product_skus
                    SET stock = stock - ?
                    WHERE sku_id = ? AND stock >= ?
                    """,
                    (item.qty, item.sku_id, item.qty),
                )
                if cursor.rowcount != 1:
                    raise DomainError(
                        "INSUFFICIENT_STOCK",
                        f"Không đủ tồn kho cho {item.product_name} ({item.size}/{item.color}).",
                        409,
                    )

            order_id = f"ORD-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
            conn.execute(
                """
                INSERT INTO orders (
                    order_id, session_id, status, subtotal_vnd, discount_vnd,
                    shipping_fee_vnd, total_vnd, promo_code,
                    customer_name, customer_phone, shipping_address
                ) VALUES (?, ?, 'paid', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    session_id,
                    summary.subtotal_vnd,
                    summary.discount_vnd,
                    summary.shipping_fee_vnd,
                    summary.total_vnd,
                    summary.promo_code,
                    (customer_name or "Khách Demo").strip(),
                    (customer_phone or "0900000000").strip(),
                    (shipping_address or "Địa chỉ giao hàng giả lập").strip(),
                ),
            )

            for item in summary.items:
                conn.execute(
                    """
                    INSERT INTO order_items (
                        order_id, sku_id, product_id, product_name,
                        size, color, unit_price_vnd, qty, line_total_vnd
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        item.sku_id,
                        item.product_id,
                        item.product_name,
                        item.size,
                        item.color,
                        item.unit_price_vnd,
                        item.qty,
                        item.line_total_vnd,
                    ),
                )

            conn.execute("DELETE FROM cart_items WHERE session_id = ?", (session_id,))
            conn.execute(
                """
                UPDATE carts
                SET promo_code = NULL, state = 'paid', confirm_token = NULL, updated_at = datetime('now')
                WHERE session_id = ?
                """,
                (session_id,),
            )

            order_view = self._fetch_order(conn, order_id)
            empty_cart, state = self._build_cart_summary(conn, session_id)
            assert order_view is not None
            return order_view, empty_cart, state

    def _fetch_order(self, conn: sqlite3.Connection, order_id: str) -> OrderView | None:
        row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        if not row:
            return None
        item_rows = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC",
            (order_id,),
        ).fetchall()
        items = [
            OrderItemView(
                sku_id=r["sku_id"],
                product_id=r["product_id"],
                product_name=r["product_name"],
                size=r["size"],
                color=r["color"],
                unit_price_vnd=int(r["unit_price_vnd"]),
                qty=int(r["qty"]),
                line_total_vnd=int(r["line_total_vnd"]),
            )
            for r in item_rows
        ]
        return OrderView(
            order_id=row["order_id"],
            session_id=row["session_id"],
            status=row["status"],
            subtotal_vnd=int(row["subtotal_vnd"]),
            discount_vnd=int(row["discount_vnd"]),
            shipping_fee_vnd=int(row["shipping_fee_vnd"]),
            total_vnd=int(row["total_vnd"]),
            promo_code=row["promo_code"],
            customer_name=row["customer_name"],
            customer_phone=row["customer_phone"],
            shipping_address=row["shipping_address"],
            created_at=row["created_at"],
            items=items,
        )

    def get_order(self, order_id: str) -> OrderView | None:
        with self._connect() as conn:
            return self._fetch_order(conn, order_id)

    def list_orders(self, session_id: str | None = None, limit: int = 20) -> list[OrderView]:
        with self._connect() as conn:
            if session_id:
                rows = conn.execute(
                    "SELECT order_id FROM orders WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                    (session_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT order_id FROM orders ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            result: list[OrderView] = []
            for r in rows:
                o = self._fetch_order(conn, r["order_id"])
                if o:
                    result.append(o)
            return result

    def save_trace(
        self,
        trace_id: str,
        session_id: str,
        endpoint: str,
        request_data: dict[str, Any],
        response_data: dict[str, Any],
        events: list[dict[str, Any]],
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        latency_ms: int = 0,
        error_code: str | None = None,
    ) -> None:
        with self._connect(transactional=True) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO traces (
                    trace_id, session_id, endpoint, request_json, response_json,
                    events_json, prompt_tokens, completion_tokens, latency_ms, error_code
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    session_id,
                    endpoint,
                    json.dumps(request_data, ensure_ascii=False),
                    json.dumps(response_data, ensure_ascii=False),
                    json.dumps(events, ensure_ascii=False),
                    prompt_tokens,
                    completion_tokens,
                    latency_ms,
                    error_code,
                ),
            )

    def get_trace(self, trace_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM traces WHERE trace_id = ?", (trace_id,)).fetchone()
            if not row:
                return None
            return {
                "trace_id": row["trace_id"],
                "session_id": row["session_id"],
                "endpoint": row["endpoint"],
                "request": json.loads(row["request_json"]),
                "response": json.loads(row["response_json"]),
                "events": json.loads(row["events_json"]),
                "prompt_tokens": int(row["prompt_tokens"]),
                "completion_tokens": int(row["completion_tokens"]),
                "latency_ms": int(row["latency_ms"]),
                "error_code": row["error_code"],
                "created_at": row["created_at"],
            }

    def load_session_state(self, session_id: str) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT history_json, products_json FROM session_states WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if not row:
                return [], []
            return json.loads(row["history_json"]), json.loads(row["products_json"])

    def save_session_state(
        self,
        session_id: str,
        history: list[dict[str, str]],
        products: list[dict[str, Any]],
    ) -> None:
        with self._connect(transactional=True) as conn:
            conn.execute(
                """
                INSERT INTO session_states (session_id, history_json, products_json, updated_at)
                VALUES (?, ?, ?, datetime('now'))
                ON CONFLICT(session_id) DO UPDATE SET
                    history_json = excluded.history_json,
                    products_json = excluded.products_json,
                    updated_at = datetime('now')
                """,
                (
                    session_id,
                    json.dumps(history, ensure_ascii=False),
                    json.dumps(products, ensure_ascii=False),
                ),
            )

    def upsert_user_memory(
        self,
        scope_id: str,
        key: str,
        value: str,
        source: str = "chat",
    ) -> dict[str, Any]:
        """Update (upsert) a single long-term memory entry scoped by user/session; rejects credentials."""
        clean_key = key.strip().lower()[:64]
        clean_val = value.strip()[:500]
        if not clean_key or not clean_val:
            raise DomainError("INVALID_MEMORY", "Thiếu key hoặc value khi lưu bộ nhớ.")
        lowered = f"{clean_key} {clean_val}".lower()
        if any(tok in lowered for tok in ("sk-", "api_key", "apikey", "password", "secret", "bearer ")):
            raise DomainError("CREDENTIAL_NOT_ALLOWED", "Không được lưu thông tin xác thực/API key vào bộ nhớ dài hạn.")
        with self._connect(transactional=True) as conn:
            conn.execute(
                """
                INSERT INTO user_memories (scope_id, key, value, source, updated_at)
                VALUES (?, ?, ?, ?, datetime('now'))
                ON CONFLICT(scope_id, key) DO UPDATE SET
                    value = excluded.value,
                    source = excluded.source,
                    updated_at = datetime('now')
                """,
                (scope_id, clean_key, clean_val, source.strip()[:64] or "chat"),
            )
            row = conn.execute(
                "SELECT scope_id, key, value, source, updated_at FROM user_memories WHERE scope_id = ? AND key = ?",
                (scope_id, clean_key),
            ).fetchone()
        return dict(row) if row else {}

    def get_user_memories(self, scope_id: str) -> list[dict[str, Any]]:
        """Read all long-term memory entries for the active scope only."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT key, value, source, updated_at FROM user_memories WHERE scope_id = ? ORDER BY updated_at DESC",
                (scope_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def save_feedback(
        self,
        trace_id: str,
        session_id: str,
        rating: str,
        comment: str | None = None,
    ) -> dict[str, Any]:
        """Persist user feedback (up/down + redacted optional comment) linked to a trace_id (W03)."""
        clean_rating = rating.strip().lower()
        if clean_rating not in ("up", "down"):
            raise DomainError("INVALID_RATING", "Rating phải là 'up' hoặc 'down'.", 400)
        from app.harness.hooks import redact_secrets

        clean_comment: str | None = None
        if comment is not None and comment.strip():
            clean_comment = str(redact_secrets(comment.strip()[:500]))
        with self._connect(transactional=True) as conn:
            cur = conn.execute(
                "INSERT INTO feedback (trace_id, session_id, rating, comment) VALUES (?, ?, ?, ?)",
                (trace_id.strip()[:100], session_id.strip()[:100], clean_rating, clean_comment),
            )
            row_id = cur.lastrowid
            row = conn.execute(
                "SELECT id, trace_id, session_id, rating, comment, created_at FROM feedback WHERE id = ?",
                (row_id,),
            ).fetchone()
        return dict(row) if row else {}

    def get_ops_metrics(
        self,
        pricing: dict[str, tuple[float, float]],
        window_days: int = 30,
    ) -> dict[str, Any]:
        """Aggregate SLO latency/error metrics, estimated USD cost per model, and feedback rates (W04)."""
        days = max(1, min(int(window_days), 365))
        default_price = pricing.get("_default", (0.27, 1.10))

        with self._connect() as conn:
            trace_rows = conn.execute(
                """
                SELECT prompt_tokens, completion_tokens, latency_ms, error_code, events_json
                FROM traces
                WHERE created_at >= datetime('now', ?)
                ORDER BY created_at DESC
                """,
                (f"-{days} days",),
            ).fetchall()
            fb_rows = conn.execute(
                """
                SELECT rating, COUNT(*) AS cnt
                FROM feedback
                WHERE created_at >= datetime('now', ?)
                GROUP BY rating
                """,
                (f"-{days} days",),
            ).fetchall()

        total_requests = len(trace_rows)
        error_count = 0
        latencies: list[int] = []
        total_prompt = 0
        total_completion = 0
        by_model_tokens: dict[str, dict[str, float]] = {}

        for row in trace_rows:
            p_tok = int(row["prompt_tokens"] or 0)
            c_tok = int(row["completion_tokens"] or 0)
            latencies.append(int(row["latency_ms"] or 0))
            if row["error_code"]:
                error_count += 1
            total_prompt += p_tok
            total_completion += c_tok

            # Attribute trace prompt/completion tokens proportionally to models recorded in events
            model_weights: dict[str, int] = {}
            try:
                events = json.loads(row["events_json"] or "[]")
            except (json.JSONDecodeError, TypeError):
                events = []
            for ev in events:
                if not isinstance(ev, dict):
                    continue
                if ev.get("step") in ("orchestrator_plan", "worker_turn", "worker_finalize"):
                    model_name = str(ev.get("model") or "").strip()
                    tok = int(ev.get("tokens") or 0)
                    if model_name:
                        model_weights[model_name] = model_weights.get(model_name, 0) + max(tok, 1)

            if not model_weights:
                model_weights = {"_default": 1}

            total_w = float(sum(model_weights.values()))
            for model_name, w in model_weights.items():
                frac = w / total_w
                bucket = by_model_tokens.setdefault(
                    model_name,
                    {"prompt_tokens": 0.0, "completion_tokens": 0.0, "calls": 0.0},
                )
                bucket["prompt_tokens"] += p_tok * frac
                bucket["completion_tokens"] += c_tok * frac
                bucket["calls"] += 1.0

        latencies.sort()

        def _pct(vals: list[int], pct: float) -> int:
            if not vals:
                return 0
            idx = int(round((len(vals) - 1) * pct))
            idx = max(0, min(idx, len(vals) - 1))
            return int(vals[idx])

        def _lookup_price(model_name: str) -> tuple[float, float]:
            if model_name in pricing:
                return pricing[model_name]
            low = model_name.lower()
            for key, price in pricing.items():
                if key == "_default":
                    continue
                k_low = key.lower()
                if k_low.startswith(low) or low.startswith(k_low):
                    return price
            return default_price

        by_model_report: dict[str, dict[str, Any]] = {}
        total_cost = 0.0
        for model_name, bucket in sorted(by_model_tokens.items()):
            in_price, out_price = _lookup_price(model_name)
            p_val = bucket["prompt_tokens"]
            c_val = bucket["completion_tokens"]
            est_cost = (p_val / 1_000_000.0) * in_price + (c_val / 1_000_000.0) * out_price
            total_cost += est_cost
            by_model_report[model_name] = {
                "prompt_tokens": int(round(p_val)),
                "completion_tokens": int(round(c_val)),
                "total_tokens": int(round(p_val + c_val)),
                "price_per_1m_in_usd": in_price,
                "price_per_1m_out_usd": out_price,
                "est_cost_usd": round(est_cost, 6),
                "trace_appearances": int(bucket["calls"]),
            }

        fb_counts = {"up": 0, "down": 0}
        for r in fb_rows:
            if r["rating"] in fb_counts:
                fb_counts[r["rating"]] = int(r["cnt"])
        fb_total = fb_counts["up"] + fb_counts["down"]
        positive_rate = round(fb_counts["up"] / fb_total, 4) if fb_total > 0 else None

        p50 = _pct(latencies, 0.50)
        p95 = _pct(latencies, 0.95)
        error_rate = round(error_count / total_requests, 4) if total_requests > 0 else 0.0
        p95_target = 15000
        err_target = 0.05
        p95_ok = p95 <= p95_target
        err_ok = error_rate <= err_target

        return {
            "window_days": days,
            "total_requests": total_requests,
            "error_count": error_count,
            "error_rate": error_rate,
            "latency_p50_ms": p50,
            "latency_p95_ms": p95,
            "total_prompt_tokens": total_prompt,
            "total_completion_tokens": total_completion,
            "total_tokens": total_prompt + total_completion,
            "by_model": by_model_report,
            "total_est_cost_usd": round(total_cost, 6),
            "avg_cost_per_request_usd": round(total_cost / total_requests, 6) if total_requests > 0 else 0.0,
            "feedback": {
                "total": fb_total,
                "up": fb_counts["up"],
                "down": fb_counts["down"],
                "positive_rate": positive_rate,
            },
            "slo": {
                "targets": {"p95_latency_ms": p95_target, "max_error_rate": err_target},
                "p95_ok": p95_ok,
                "error_rate_ok": err_ok,
                "overall_ok": p95_ok and err_ok,
            },
        }
