#!/usr/bin/env python3
"""Minimal JSON-RPC 2.0 MCP Server over stdio for Mini AI Sales & Advisory."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.repository import FREE_SHIPPING_THRESHOLD_VND, SHIPPING_FEE_VND, DomainError, SalesRepository  # noqa: E402
from app.db.seed import DEFAULT_DB_PATH  # noqa: E402
from mcp_server.schemas import MCP_RESOURCES, MCP_TOOLS  # noqa: E402

PROTOCOL_VERSION = "2024-11-05"


def execute_tool(repo: SalesRepository, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "search_catalog":
        items = repo.search_products(
            q=args.get("q"),
            category=args.get("category"),
            gender=args.get("gender"),
            fit=args.get("fit"),
            color=args.get("color"),
            feature=args.get("feature"),
            max_price_vnd=args.get("max_price_vnd"),
            limit=int(args.get("limit", 4)),
        )
        return {"items": [item.model_dump() for item in items], "total": len(items)}

    if name == "get_product_detail":
        product = repo.get_product_description(str(args["product_id"]))
        if not product:
            raise DomainError("PRODUCT_NOT_FOUND", f"Không tìm thấy sản phẩm '{args['product_id']}'.", 404)
        return product

    if name == "check_sku_stock":
        return repo.check_sku_stock(str(args["sku_id"]))

    if name == "recommend_size":
        return repo.recommend_size(
            product_id=args.get("product_id"),
            category=args.get("category"),
            gender=str(args.get("gender") or "male"),
            fit=str(args.get("fit") or "regular"),
            height_cm=args.get("height_cm"),
            weight_kg=args.get("weight_kg"),
            chest_cm=args.get("chest_cm"),
            waist_cm=args.get("waist_cm"),
            hip_cm=args.get("hip_cm"),
            prefer_loose=bool(args.get("prefer_loose", False)),
        )

    if name == "get_cart":
        cart, state = repo.get_cart(str(args["session_id"]))
        return {"state": state, "cart_summary": cart.model_dump()}

    if name == "lookup_order":
        order = repo.get_order(str(args["order_id"]))
        if not order:
            raise DomainError("ORDER_NOT_FOUND", f"Không tìm thấy đơn hàng '{args['order_id']}'.", 404)
        return order.model_dump()

    if name == "get_promos":
        res = read_resource_content(repo, "sales://promos")
        return json.loads(res["text"])

    if name == "cart_upsert":
        cart, state = repo.upsert_cart_item(
            session_id=str(args["session_id"]),
            sku_id=str(args["sku_id"]),
            qty=int(args["qty"]),
            additive=bool(args.get("additive", True)),
        )
        return {"state": state, "cart_summary": cart.model_dump()}

    if name == "apply_promo":
        cart, state = repo.apply_promo_code(str(args["session_id"]), str(args["code"]))
        return {"state": state, "cart_summary": cart.model_dump()}

    if name == "prepare_checkout":
        cart, state = repo.proceed_to_checkout(str(args["session_id"]))
        return {"state": state, "cart_summary": cart.model_dump()}

    if name == "create_order":
        order, cart, state = repo.confirm_and_create_order(
            session_id=str(args["session_id"]),
            confirm_token=args.get("confirm_token"),
            customer_name=args.get("customer_name"),
            customer_phone=args.get("customer_phone"),
            shipping_address=args.get("shipping_address"),
        )
        return {"state": state, "order": order.model_dump(), "cart_summary": cart.model_dump()}

    raise DomainError("UNKNOWN_TOOL", f"Tool '{name}' không tồn tại.", 404)


def read_resource_content(repo: SalesRepository, uri: str) -> Dict[str, Any]:
    if uri == "sales://promos":
        with repo._connect() as conn:
            rows = conn.execute(
                "SELECT code, discount_percent, min_order_vnd, max_discount_vnd, description "
                "FROM promo_codes WHERE is_active = 1 ORDER BY min_order_vnd ASC"
            ).fetchall()
        payload = {
            "shipping_fee_vnd": SHIPPING_FEE_VND,
            "free_shipping_threshold_vnd": FREE_SHIPPING_THRESHOLD_VND,
            "promo_codes": [dict(r) for r in rows],
        }
        return {
            "uri": uri,
            "mimeType": "application/json",
            "text": json.dumps(payload, ensure_ascii=False, indent=2),
        }

    if uri == "sales://size-guide":
        path = PROJECT_ROOT / "docs" / "size-guide.md"
        if not path.is_file():
            raise DomainError("RESOURCE_NOT_FOUND", f"Không tìm thấy resource '{uri}'.", 404)
        return {
            "uri": uri,
            "mimeType": "text/markdown",
            "text": path.read_text(encoding="utf-8"),
        }

    raise DomainError("RESOURCE_NOT_FOUND", f"Resource '{uri}' không tồn tại.", 404)


def handle_rpc_request(repo: SalesRepository, req: Dict[str, Any]) -> Dict[str, Any]:
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "serverInfo": {"name": "sales-mcp", "version": "0.2.0"},
                "capabilities": {"tools": {}, "resources": {}},
            },
        }

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": MCP_TOOLS},
        }

    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"resources": MCP_RESOURCES},
        }

    if method == "resources/read":
        uri = str(params.get("uri") or "")
        try:
            content = read_resource_content(repo, uri)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"contents": [content]},
            }
        except DomainError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32002, "message": exc.message},
            }

    if method == "tools/call":
        name = str(params.get("name") or "")
        arguments = params.get("arguments") or {}
        try:
            data = execute_tool(repo, name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                    "isError": False,
                },
            }
        except DomainError as exc:
            err_payload = {"error": {"code": exc.code, "message": exc.message}}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(err_payload, ensure_ascii=False)}],
                    "isError": True,
                },
            }
        except Exception as exc:
            err_payload = {"error": {"code": "TOOL_EXECUTION_ERROR", "message": str(exc)}}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(err_payload, ensure_ascii=False)}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> None:
    db_path = Path(os.getenv("SALES_DB_PATH", str(DEFAULT_DB_PATH)))
    repo = SalesRepository(db_path)
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        # Notifications without id require no response
        if "id" not in req:
            continue

        resp = handle_rpc_request(repo, req)
        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
