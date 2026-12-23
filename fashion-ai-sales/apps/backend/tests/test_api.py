from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.db.seed import seed_database
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "api_test.db"
    seed_database(db_path)
    return TestClient(create_app(db_path=db_path, use_agent_harness=False))


def test_health_and_catalog_endpoints(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.get("/api/health").json() == {"status": "ok"}

    res = client.get("/api/products", params={"category": "shirt", "max_price": 500000})
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 2

    detail = client.get("/api/products/shirt-bamboo-01")
    assert detail.status_code == 200
    assert detail.json()["product_id"] == "shirt-bamboo-01"

    missing = client.get("/api/products/does-not-exist")
    assert missing.status_code == 404


def test_chat_and_action_checkout_flow(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    session_id = "sess_api_01"

    # 1. Chat returns products with size recommendation and trace
    chat_res = client.post(
        "/api/chat",
        json={"session_id": session_id, "message": "Nam 1m75 70kg cần sơ mi ít nhăn màu trắng dưới 500k"},
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    assert chat_data["trace_id"].startswith("tr_")
    assert len(chat_data["product_cards"]) >= 1
    assert chat_data["product_cards"][0]["recommended_size"] == "L"

    # Verify trace endpoint
    trace_res = client.get(f"/api/traces/{chat_data['trace_id']}")
    assert trace_res.status_code == 200

    # 2. View size chart action
    size_res = client.post(
        "/api/actions",
        json={"session_id": session_id, "type": "view_size_chart", "payload": {"product_id": "shirt-bamboo-01"}},
    )
    assert size_res.status_code == 200
    assert len(size_res.json()["citations"]) == 1

    # 3. Add to cart action
    add_res = client.post(
        "/api/actions",
        json={"session_id": session_id, "type": "add_to_cart", "payload": {"sku_id": "shirt-bamboo-01-L-WHT", "qty": 1}},
    )
    assert add_res.status_code == 200
    assert add_res.json()["state"] == "cart"
    assert add_res.json()["cart_summary"]["subtotal_vnd"] == 420000

    # 4. Out-of-stock returns structured error
    oos_res = client.post(
        "/api/actions",
        json={"session_id": session_id, "type": "add_to_cart", "payload": {"sku_id": "shirt-bamboo-01-XL-WHT", "qty": 1}},
    )
    assert oos_res.status_code == 200
    assert oos_res.json()["error"]["code"] == "OUT_OF_STOCK"

    # 5. Proceed to checkout -> confirm token -> pay
    chk_res = client.post(
        "/api/actions",
        json={"session_id": session_id, "type": "proceed_to_checkout", "payload": {}},
    )
    assert chk_res.status_code == 200
    chk_data = chk_res.json()
    assert chk_data["state"] == "confirm"
    token = chk_data["cart_summary"]["confirm_token"]
    assert token

    pay_res = client.post(
        "/api/actions",
        json={
            "session_id": session_id,
            "type": "confirm_payment",
            "payload": {"confirm_token": token, "customer_name": "Test User"},
        },
    )
    assert pay_res.status_code == 200
    pay_data = pay_res.json()
    assert pay_data["state"] == "paid"
    order_id = pay_data["order"]["order_id"]

    # 6. Lookup order endpoint
    order_res = client.get(f"/api/orders/{order_id}")
    assert order_res.status_code == 200
    assert order_res.json()["status"] == "paid"
