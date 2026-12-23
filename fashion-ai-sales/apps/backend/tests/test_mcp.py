from __future__ import annotations

from pathlib import Path

from app.db.repository import SalesRepository
from app.db.seed import seed_database
from app.harness.mcp_client import SalesMCPClient


def test_mcp_stdio_roundtrip(tmp_path: Path) -> None:
    db_path = tmp_path / "mcp_test.db"
    seed_database(db_path)
    repo = SalesRepository(db_path)
    client = SalesMCPClient(repo, use_stdio=True)
    try:
        tools = client.list_tools()
        names = {t.name for t in tools}
        assert "search_catalog" in names
        assert "recommend_size" in names
        assert "create_order" in names

        data, is_err = client.call_tool(
            "search_catalog",
            {"category": "shirt", "gender": "male", "max_price_vnd": 500000, "limit": 2},
        )
        assert not is_err
        assert data["total"] >= 1
        assert data["items"][0]["price_vnd"] <= 500000

        promos_data, promos_err = client.call_tool("get_promos", {})
        assert not promos_err
        assert any(p["code"] == "WELCOME10" for p in promos_data["promo_codes"])

        # Error propagation via isError=True
        err_data, is_err2 = client.call_tool("check_sku_stock", {"sku_id": "DOES-NOT-EXIST"})
        assert is_err2 is True
        assert err_data["error"]["code"] == "SKU_NOT_FOUND"

        # MCP Resources (resources/list & resources/read)
        resources = client.list_resources()
        uris = {r["uri"] for r in resources}
        assert "sales://promos" in uris
        assert "sales://size-guide" in uris

        promos_res, p_err = client.read_resource("sales://promos")
        assert p_err is False
        assert promos_res["mimeType"] == "application/json"
        assert "WELCOME10" in promos_res["text"]

        size_res, s_err = client.read_resource("sales://size-guide")
        assert s_err is False
        assert size_res["mimeType"] == "text/markdown"
        assert "Bảng size áo nam" in size_res["text"]

        missing_res, m_err = client.read_resource("sales://missing")
        assert m_err is True
        assert missing_res["error"]["code"] == -32002
    finally:
        client.close()
