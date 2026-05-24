"""
Zentria Flow — MCP Server (Model Context Protocol)
Exposes Zentria Flow tools to AI agents (Claude, GPT-4, etc.)

Usage:
  python mcp_server.py

Environment:
  MCP_API_BASE_URL  — Base URL of the Zentria Flow API  (default: http://localhost:8000)
  MCP_API_KEY       — A valid zf_live_xxx key for testing  (optional; agents provide their own)

MCP Clients connect via stdio (default) or SSE transport.
All tools require the caller to provide an API key — this server does NOT hard-code credentials.
"""

import asyncio
import json
import os
import sys
import logging
from typing import Any, Optional

import httpx

# ─── MCP SDK ─────────────────────────────────────────────────────────────────
# pip install mcp
try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import (
        Tool,
        TextContent,
        CallToolResult,
        ListToolsResult,
    )
except ImportError:
    print(
        "ERROR: MCP SDK not installed. Run: pip install mcp",
        file=sys.stderr,
    )
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("zentria-mcp")

API_BASE = os.environ.get("MCP_API_BASE_URL", "https://api.zentriaflow.com/api")

# ─── Helper ───────────────────────────────────────────────────────────────────

async def _call(
    method: str,
    path: str,
    api_key: str,
    *,
    params: Optional[dict] = None,
    json_body: Optional[dict] = None,
) -> dict:
    """Make an authenticated request to the Zentria Flow REST API."""
    url = f"{API_BASE}{path}"
    headers = {
        "X-API-Key": api_key,
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.request(
            method,
            url,
            headers=headers,
            params=params,
            json=json_body,
        )
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text, "status_code": resp.status_code}
        if resp.status_code >= 400:
            data["_error"] = True
            data["_status"] = resp.status_code
        return data


def _ok(data: Any) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(data, indent=2))])


def _err(msg: str) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=f"ERROR: {msg}")], isError=True)


def _require(args: dict, *keys: str) -> Optional[str]:
    """Return first missing key name, or None if all present."""
    for k in keys:
        if not args.get(k):
            return k
    return None


# ─── Tool definitions ─────────────────────────────────────────────────────────

TOOLS: list[Tool] = [
    Tool(
        name="get_me",
        description="Get info about the authenticated Zentria Flow user (account, plan, scopes).",
        inputSchema={
            "type": "object",
            "properties": {
                "api_key": {"type": "string", "description": "Zentria Flow API key (zf_live_xxx)"},
            },
            "required": ["api_key"],
        },
    ),
    Tool(
        name="list_orders",
        description="List orders from all connected e-commerce platforms (Shopify, WooCommerce, İkas).",
        inputSchema={
            "type": "object",
            "properties": {
                "api_key":  {"type": "string", "description": "Zentria Flow API key"},
                "platform": {"type": "string", "description": "Filter by platform: shopify | woocommerce | ikas"},
                "limit":    {"type": "integer", "default": 50, "description": "Max results (1-200)"},
                "offset":   {"type": "integer", "default": 0,  "description": "Pagination offset"},
            },
            "required": ["api_key"],
        },
    ),
    Tool(
        name="get_order",
        description="Get a single order by order ID or external order ID.",
        inputSchema={
            "type": "object",
            "properties": {
                "api_key":  {"type": "string", "description": "Zentria Flow API key"},
                "order_id": {"type": "string", "description": "Order ID or external platform order ID"},
            },
            "required": ["api_key", "order_id"],
        },
    ),
    Tool(
        name="list_products",
        description="List products from connected stores.",
        inputSchema={
            "type": "object",
            "properties": {
                "api_key":  {"type": "string", "description": "Zentria Flow API key"},
                "platform": {"type": "string", "description": "Filter by platform: shopify | woocommerce | ikas"},
                "limit":    {"type": "integer", "default": 50},
                "offset":   {"type": "integer", "default": 0},
            },
            "required": ["api_key"],
        },
    ),
    Tool(
        name="supply_chain_status",
        description=(
            "Get a supply chain health overview: connected platforms, total orders, "
            "pending orders, and low-stock item count."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "api_key": {"type": "string", "description": "Zentria Flow API key"},
            },
            "required": ["api_key"],
        },
    ),
    Tool(
        name="analyze_product",
        description=(
            "AI-powered supply chain analysis for a product or SKU. "
            "Returns demand forecast, reorder point, safety stock, and recommended order quantity."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "api_key":       {"type": "string", "description": "Zentria Flow API key"},
                "product_name":  {"type": "string", "description": "Product name"},
                "sku":           {"type": "string", "description": "SKU (optional)"},
                "category":      {"type": "string", "description": "Product category (optional)"},
                "origin_country":{"type": "string", "description": "2-letter country code, e.g. CN, TR"},
                "monthly_sales": {"type": "integer", "description": "Known monthly sales volume (optional)"},
            },
            "required": ["api_key", "product_name"],
        },
    ),
    Tool(
        name="calculate_landed_cost",
        description=(
            "Calculate total landed cost for an imported product including duty, freight, "
            "and insurance. Returns per-unit breakdown."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "api_key":              {"type": "string", "description": "Zentria Flow API key"},
                "product_description":  {"type": "string", "description": "Product description"},
                "origin_country":       {"type": "string", "description": "2-letter origin country code (e.g. CN)"},
                "destination_country":  {"type": "string", "description": "2-letter destination country code (e.g. US)"},
                "unit_value_usd":       {"type": "number", "description": "Unit value in USD"},
                "quantity":             {"type": "integer", "default": 1, "description": "Order quantity"},
                "freight_cost_usd":     {"type": "number", "default": 0, "description": "Total freight cost in USD"},
                "insurance_usd":        {"type": "number", "default": 0, "description": "Insurance cost in USD"},
            },
            "required": ["api_key", "product_description", "origin_country", "destination_country", "unit_value_usd"],
        },
    ),
    Tool(
        name="lookup_hs_code",
        description=(
            "Look up the Harmonized System (HS) tariff code for a product. "
            "Useful for customs classification and duty calculation."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "api_key":              {"type": "string", "description": "Zentria Flow API key"},
                "product_description":  {"type": "string", "description": "Product description"},
                "origin_country":       {"type": "string", "description": "2-letter origin country code (optional)"},
                "destination_country":  {"type": "string", "description": "2-letter destination country code (optional)"},
            },
            "required": ["api_key", "product_description"],
        },
    ),
    Tool(
        name="inventory_alerts",
        description="Get products that are below the low-stock threshold.",
        inputSchema={
            "type": "object",
            "properties": {
                "api_key":   {"type": "string", "description": "Zentria Flow API key"},
                "threshold": {"type": "integer", "default": 10, "description": "Low-stock threshold (default 10)"},
            },
            "required": ["api_key"],
        },
    ),
    Tool(
        name="list_webhooks",
        description="List registered API webhooks for the authenticated user.",
        inputSchema={
            "type": "object",
            "properties": {
                "api_key": {"type": "string", "description": "Zentria Flow API key"},
            },
            "required": ["api_key"],
        },
    ),
    Tool(
        name="register_webhook",
        description=(
            "Register a webhook to receive Zentria Flow events. "
            "Valid events: order.created, order.updated, order.cancelled, "
            "inventory.low_stock, inventory.out_of_stock, supply_chain.risk_detected, "
            "billing.subscription_created, billing.subscription_cancelled."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "api_key": {"type": "string", "description": "Zentria Flow API key"},
                "url":     {"type": "string", "description": "HTTPS URL to receive webhook payloads"},
                "events":  {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of event types to subscribe to",
                },
                "secret":  {"type": "string", "description": "Optional signing secret (auto-generated if omitted)"},
            },
            "required": ["api_key", "url", "events"],
        },
    ),
]


# ─── Server ───────────────────────────────────────────────────────────────────

server = Server("zentria-flow")


@server.list_tools()
async def list_tools() -> ListToolsResult:
    return ListToolsResult(tools=TOOLS)


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> CallToolResult:
    api_key = arguments.get("api_key", "")
    if not api_key or not api_key.startswith("zf_live_"):
        return _err("api_key is required and must start with 'zf_live_'")

    try:
        # ── get_me ────────────────────────────────────────────────────────────
        if name == "get_me":
            data = await _call("GET", "/v1/me", api_key)
            return _ok(data)

        # ── list_orders ───────────────────────────────────────────────────────
        elif name == "list_orders":
            params = {
                "limit":  arguments.get("limit", 50),
                "offset": arguments.get("offset", 0),
            }
            if arguments.get("platform"):
                params["platform"] = arguments["platform"]
            data = await _call("GET", "/v1/orders", api_key, params=params)
            return _ok(data)

        # ── get_order ─────────────────────────────────────────────────────────
        elif name == "get_order":
            missing = _require(arguments, "order_id")
            if missing:
                return _err(f"Missing required argument: {missing}")
            data = await _call("GET", f"/v1/orders/{arguments['order_id']}", api_key)
            return _ok(data)

        # ── list_products ─────────────────────────────────────────────────────
        elif name == "list_products":
            params = {
                "limit":  arguments.get("limit", 50),
                "offset": arguments.get("offset", 0),
            }
            if arguments.get("platform"):
                params["platform"] = arguments["platform"]
            data = await _call("GET", "/v1/products", api_key, params=params)
            return _ok(data)

        # ── supply_chain_status ───────────────────────────────────────────────
        elif name == "supply_chain_status":
            data = await _call("GET", "/v1/supply-chain/status", api_key)
            return _ok(data)

        # ── analyze_product ───────────────────────────────────────────────────
        elif name == "analyze_product":
            missing = _require(arguments, "product_name")
            if missing:
                return _err(f"Missing required argument: {missing}")
            body = {
                "product_name":   arguments["product_name"],
                "sku":            arguments.get("sku"),
                "category":       arguments.get("category"),
                "origin_country": arguments.get("origin_country"),
                "monthly_sales":  arguments.get("monthly_sales"),
            }
            data = await _call("POST", "/v1/supply-chain/analyze", api_key, json_body=body)
            return _ok(data)

        # ── calculate_landed_cost ─────────────────────────────────────────────
        elif name == "calculate_landed_cost":
            missing = _require(arguments, "product_description", "origin_country", "destination_country", "unit_value_usd")
            if missing:
                return _err(f"Missing required argument: {missing}")
            body = {
                "product_description": arguments["product_description"],
                "origin_country":      arguments["origin_country"],
                "destination_country": arguments["destination_country"],
                "unit_value_usd":      arguments["unit_value_usd"],
                "quantity":            arguments.get("quantity", 1),
                "freight_cost_usd":    arguments.get("freight_cost_usd", 0),
                "insurance_usd":       arguments.get("insurance_usd", 0),
            }
            data = await _call("POST", "/v1/landed-cost/calculate", api_key, json_body=body)
            return _ok(data)

        # ── lookup_hs_code ────────────────────────────────────────────────────
        elif name == "lookup_hs_code":
            missing = _require(arguments, "product_description")
            if missing:
                return _err(f"Missing required argument: {missing}")
            body = {
                "product_description": arguments["product_description"],
                "origin_country":      arguments.get("origin_country"),
                "destination_country": arguments.get("destination_country"),
            }
            data = await _call("POST", "/v1/hs-code/lookup", api_key, json_body=body)
            return _ok(data)

        # ── inventory_alerts ──────────────────────────────────────────────────
        elif name == "inventory_alerts":
            params = {"threshold": arguments.get("threshold", 10)}
            data = await _call("GET", "/v1/inventory/alerts", api_key, params=params)
            return _ok(data)

        # ── list_webhooks ─────────────────────────────────────────────────────
        elif name == "list_webhooks":
            data = await _call("GET", "/v1/webhooks", api_key)
            return _ok(data)

        # ── register_webhook ──────────────────────────────────────────────────
        elif name == "register_webhook":
            missing = _require(arguments, "url", "events")
            if missing:
                return _err(f"Missing required argument: {missing}")
            body = {
                "url":    arguments["url"],
                "events": arguments["events"],
                "secret": arguments.get("secret"),
            }
            data = await _call("POST", "/v1/webhooks", api_key, json_body=body)
            return _ok(data)

        else:
            return _err(f"Unknown tool: {name}")

    except httpx.TimeoutException:
        return _err("Request to Zentria Flow API timed out.")
    except Exception as exc:
        logger.exception("Tool %s failed", name)
        return _err(str(exc))


# ─── Entry point ──────────────────────────────────────────────────────────────

async def main():
    logger.info("Zentria Flow MCP Server starting (stdio transport)")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(main())
