from __future__ import annotations

from pathlib import Path

import pytest

from app.db.repository import (
    DomainError,
    SalesRepository,
    compute_discount,
    compute_shipping_fee,
)
from app.db.seed import seed_database


@pytest.fixture()
def repo(tmp_path: Path) -> SalesRepository:
    db_path = tmp_path / "test_sales.db"
    seed_database(db_path)
    return SalesRepository(db_path)


def test_pricing_and_shipping_helpers() -> None:
    assert compute_shipping_fee(0) == 0
    assert compute_shipping_fee(499000) == 30000
    assert compute_shipping_fee(500000) == 0

    promo = {"min_order_vnd": 300000, "discount_percent": 10, "max_discount_vnd": 100000}
    assert compute_discount(250000, promo) == 0
    assert compute_discount(400000, promo) == 40000
    assert compute_discount(1500000, promo) == 100000


def test_search_products_filters(repo: SalesRepository) -> None:
    shirts = repo.search_products(category="shirt", gender="male", feature="ít nhăn", max_price_vnd=500000)
    assert len(shirts) >= 2
    assert all(p.category == "shirt" and p.price_vnd <= 500000 for p in shirts)

    none_found = repo.search_products(category="shirt", max_price_vnd=10000)
    assert none_found == []


def test_recommend_size_logic(repo: SalesRepository) -> None:
    # Missing measurements
    missing = repo.recommend_size(product_id="shirt-bamboo-01")
    assert missing["status"] == "need_info"
    assert missing["recommended_size"] is None
    assert "height_cm" in missing["missing_fields"]

    # Normal male shirt
    normal = repo.recommend_size(product_id="shirt-bamboo-01", height_cm=175, weight_kg=71)
    assert normal["status"] == "ok"
    assert normal["recommended_size"] == "L"

    # Slim fit upper edge bumps up one size
    slim_bump = repo.recommend_size(product_id="shirt-oxford-02", height_cm=172, weight_kg=67)
    assert slim_bump["status"] == "ok"
    assert slim_bump["recommended_size"] == "L"

    # Primary measurement (chest) takes priority over weight
    by_chest = repo.recommend_size(product_id="shirt-bamboo-01", height_cm=170, weight_kg=64, chest_cm=103)
    assert by_chest["recommended_size"] == "L"


def test_cart_stock_guards_and_promo(repo: SalesRepository) -> None:
    session = "sess_stock"

    # Out-of-stock SKU must fail
    with pytest.raises(DomainError) as exc:
        repo.upsert_cart_item(session, "shirt-bamboo-01-XL-WHT", 1)
    assert exc.value.code == "OUT_OF_STOCK"

    # Low-stock SKU allows 1, rejects 2
    cart, state = repo.upsert_cart_item(session, "shirt-oxford-02-L-WHT", 1)
    assert state == "cart"
    assert cart.subtotal_vnd == 389000
    assert cart.shipping_fee_vnd == 30000

    with pytest.raises(DomainError) as exc2:
        repo.upsert_cart_item(session, "shirt-oxford-02-L-WHT", 1, additive=True)
    assert exc2.value.code == "INSUFFICIENT_STOCK"

    # Apply WELCOME10 (10% off >= 300k)
    cart, _ = repo.apply_promo_code(session, "welcome10")
    assert cart.promo_code == "WELCOME10"
    assert cart.discount_vnd == 38900
    assert cart.shipping_fee_vnd == 30000
    assert cart.total_vnd == 389000 - 38900 + 30000

    # Invalid promo code rejected
    with pytest.raises(DomainError) as exc3:
        repo.apply_promo_code(session, "FAKE90")
    assert exc3.value.code == "PROMO_NOT_FOUND"


def test_checkout_requires_confirmation_and_decrements_stock(repo: SalesRepository) -> None:
    session = "sess_checkout"
    sku_id = "shirt-bamboo-01-L-WHT"
    initial_stock = repo.check_sku_stock(sku_id)["stock"]

    repo.upsert_cart_item(session, sku_id, 2)

    # Cannot confirm without proceeding to checkout
    with pytest.raises(DomainError) as exc:
        repo.confirm_and_create_order(session, confirm_token="bad_token")
    assert exc.value.code == "INVALID_CHECKOUT_STATE"

    cart, state = repo.proceed_to_checkout(session)
    assert state == "confirm"
    assert cart.confirm_token is not None
    # 2 * 420k = 840k >= 500k -> free shipping
    assert cart.shipping_fee_vnd == 0

    # Wrong token rejected
    with pytest.raises(DomainError) as exc2:
        repo.confirm_and_create_order(session, confirm_token="wrong")
    assert exc2.value.code == "INVALID_CONFIRM_TOKEN"

    # Valid confirmation creates order and decrements stock atomically
    order, empty_cart, final_state = repo.confirm_and_create_order(
        session_id=session,
        confirm_token=cart.confirm_token,
        customer_name="Nguyen Van A",
        customer_phone="0912345678",
        shipping_address="123 Le Loi, Q1, TP.HCM",
    )
    assert final_state == "paid"
    assert empty_cart.items == []
    assert order.order_id.startswith("ORD-")
    assert order.total_vnd == 840000
    assert len(order.items) == 1
    assert repo.check_sku_stock(sku_id)["stock"] == initial_stock - 2

    fetched = repo.get_order(order.order_id)
    assert fetched is not None
    assert fetched.order_id == order.order_id
