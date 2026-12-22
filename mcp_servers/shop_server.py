"""NovaShop MCP server (stdio): the support tools, published ONCE, usable by any MCP client.

Run standalone:  python mcp_servers/shop_server.py
Inspect it:      npx @modelcontextprotocol/inspector python mcp_servers/shop_server.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from agentic.shop import Shop  # noqa: E402

mcp = FastMCP("novashop")
shop = Shop()
KB = ROOT / "data" / "shop" / "kb"


# ------------------------------------------------------------------ tools
@mcp.tool()
def list_orders(email: str) -> dict:
    """List all orders placed with this e-mail address (id, product, price, status)."""
    return shop.list_orders(email)


_index = None


@mcp.tool()
def search_help_center(query: str, k: int = 3) -> str:
    """Search NovaShop help-center articles (shipping, returns, payments, warranty, account, promotions).
    Uses the vector store configured in .env (VECTOR_STORE=memory | weaviate | azure_search)."""
    global _index
    if _index is None:   # built lazily so the server starts instantly
        from agentic.shop import build_index
        _index, _ = build_index()
    from agentic.rag import format_context
    return format_context(_index.search(query, k=k)) or "No results."


@mcp.tool()
def lookup_order(order_id: int, email: str) -> dict:
    """Get the details and status of an order. Requires the order number AND the customer's e-mail."""
    return shop.lookup_order(order_id, email)


@mcp.tool()
def track_package(order_id: int, email: str) -> dict:
    """Carrier, tracking number and delivery estimate for an order."""
    return shop.track_package(order_id, email)


@mcp.tool()
def check_return_eligibility(order_id: int, email: str) -> dict:
    """Can this order still be returned or refunded?"""
    return shop.check_return_eligibility(order_id, email)


@mcp.tool()
def create_refund(order_id: int, email: str, reason: str) -> dict:
    """Create a refund request. Amounts above 100 EUR go to a human for approval."""
    return shop.create_refund(order_id, email, reason)


@mcp.tool()
def cancel_order(order_id: int, email: str) -> dict:
    """Cancel an order that has not shipped yet."""
    return shop.cancel_order(order_id, email)


@mcp.tool()
def escalate_to_human(reason: str) -> dict:
    """Hand the conversation to a human agent."""
    return shop.escalate_to_human(reason)


# ------------------------------------------------------------------ resources
@mcp.resource("kb://policies")
def policies_index() -> str:
    """List of help-center articles."""
    return "\n".join(sorted(p.name for p in KB.glob("*.md")))


@mcp.resource("kb://policies/{name}")
def policy(name: str) -> str:
    """One help-center article, e.g. kb://policies/returns.md"""
    p = (KB / name).resolve()
    if KB.resolve() not in p.parents or not p.exists():
        return f"ERROR: '{name}' not found."
    return p.read_text(encoding="utf-8")


# ------------------------------------------------------------------ prompts
@mcp.prompt()
def support_agent(tone: str = "friendly") -> str:
    """Reusable system prompt for a NovaShop support agent."""
    return (f"You are NovaShop's customer-support assistant. Tone: {tone}. Use the tools for order data, "
            "never guess. Ask for order number and e-mail before sharing anything. Escalate when unsure.")


if __name__ == "__main__":
    mcp.run()
