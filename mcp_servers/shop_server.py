"""NovaShop CUSTOMER MCP server: the support tools, published ONCE, usable by any MCP client.

    python mcp_servers/shop_server.py            # stdio (default)
    python mcp_servers/shop_server.py --http     # http://127.0.0.1:8765/mcp
    npx @modelcontextprotocol/inspector .venv/bin/python mcp_servers/shop_server.py

This server is what the CHATBOT gets. It cannot approve refunds: that lives in admin_server.py (separate privileges).
Set SHOP_DB=/some/path/shop.db so the customer and admin servers share the same data.
"""
from mcp.server.fastmcp import FastMCP

from common import audited, kb_dir, make_shop, run

mcp = FastMCP("novashop")
shop = make_shop()
audit = audited(shop, "customer-bot")


# ------------------------------------------------------------------ tools
@mcp.tool()
@audit
def list_orders(email: str) -> dict:
    """List all orders placed with this e-mail address (id, product, price, status)."""
    return shop.list_orders(email)


_index = None


@mcp.tool()
def search_help_center(query: str, k: int = 3) -> str:
    """Search NovaShop help-center articles (shipping, returns, payments, warranty, products, privacy...).
    Uses the vector store and documents configured in .env (VECTOR_STORE, KB_DIR, INDEX_REUSE)."""
    global _index
    if _index is None:   # built lazily so the server starts instantly
        from agentic.shop import build_index
        _index, _ = build_index()
    from agentic.rag import format_context
    return format_context(_index.search(query, k=k)) or "No results."


@mcp.tool()
@audit
def lookup_order(order_id: int, email: str) -> dict:
    """Get the details and status of an order. Requires the order number AND the customer's e-mail."""
    return shop.lookup_order(order_id, email)


@mcp.tool()
@audit
def track_package(order_id: int, email: str) -> dict:
    """Carrier, tracking number and delivery estimate for an order."""
    return shop.track_package(order_id, email)


@mcp.tool()
@audit
def check_return_eligibility(order_id: int, email: str) -> dict:
    """Can this order still be returned or refunded?"""
    return shop.check_return_eligibility(order_id, email)


@mcp.tool()
@audit
def create_refund(order_id: int, email: str, reason: str) -> dict:
    """Create a refund request. Amounts above 100 EUR are NOT approved here: a human decides (admin server)."""
    return shop.create_refund(order_id, email, reason)


@mcp.tool()
@audit
def refund_status(order_id: int, email: str) -> dict:
    """Where is my refund? Shows the status of the refund requests of an order (approved, pending_human_approval, rejected)."""
    return shop.refund_status(order_id, email)


@mcp.tool()
@audit
def cancel_order(order_id: int, email: str) -> dict:
    """Cancel an order that has not shipped yet."""
    return shop.cancel_order(order_id, email)


@mcp.tool()
@audit
def escalate_to_human(reason: str) -> dict:
    """Hand the conversation to a human agent."""
    return shop.escalate_to_human(reason)


# ------------------------------------------------------------------ resources
@mcp.resource("kb://policies")
def policies_index() -> str:
    """List of knowledge-base documents."""
    kb = kb_dir()
    return "\n".join(sorted(str(p.relative_to(kb)) for p in kb.rglob("*.md")))


@mcp.resource("kb://policies/{name}")
def policy(name: str) -> str:
    """One knowledge-base document, e.g. kb://policies/returns.md"""
    kb = kb_dir()
    p = (kb / name).resolve()
    if kb.resolve() not in p.parents or not p.exists():   # no path traversal (../../.env)
        return f"ERROR: '{name}' not found."
    return p.read_text(encoding="utf-8")


@mcp.resource("shop://tools-overview")
def tools_overview() -> str:
    """Which tools exist and which ones can move money (read this before giving the bot write access)."""
    return ("READ  : list_orders, lookup_order, track_package, check_return_eligibility, refund_status, search_help_center\n"
            "WRITE : cancel_order (processing only), create_refund (<=100 EUR auto, above -> human), escalate_to_human\n"
            "Every call is stored in the audit table with the actor 'customer-bot'.")


# ------------------------------------------------------------------ prompts
@mcp.prompt()
def support_agent(tone: str = "friendly") -> str:
    """Reusable system prompt for a NovaShop support agent."""
    return (f"You are NovaShop's customer-support assistant. Tone: {tone}. Use the tools for order data, "
            "never guess. Ask for order number and e-mail before sharing anything. Escalate when unsure.")


@mcp.prompt()
def handle_refund_request(order_id: int, email: str) -> str:
    """Step-by-step prompt for a refund request (a workflow the server owns, any client can reuse)."""
    return (f"A customer ({email}) asks for a refund on order {order_id}. 1) call check_return_eligibility. "
            "2) If eligible, call create_refund. 3) If the result is pending_human_approval, say a human will answer "
            "within one business day and DO NOT promise the money. 4) If not eligible, explain why and offer the warranty.")


if __name__ == "__main__":
    run(mcp, 8765)
