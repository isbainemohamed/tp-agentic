"""NovaShop ADMIN MCP server: for HUMAN support agents only (never give this one to the customer chatbot).

    SHOP_DB=/tmp/shop.db python mcp_servers/admin_server.py
    SHOP_DB=/tmp/shop.db python mcp_servers/shop_server.py     # same SHOP_DB -> same orders and refunds

Why a second server? Least privilege: the bot that talks to anonymous customers must not be able to approve money,
even if a prompt injection convinces it to try. The tool simply does not exist in its toolbox.
"""
from mcp.server.fastmcp import FastMCP

from common import audited, make_shop, run

mcp = FastMCP("novashop-admin")
shop = make_shop()
audit = audited(shop, "human-agent")


# Tools return a dict, not a bare list: MCP sends a list as one text block PER ITEM, a dict as one JSON object.
@mcp.tool()
@audit
def pending_refunds() -> dict:
    """Refund requests waiting for a human decision (amount above 100 EUR)."""
    return {"pending": shop.pending_refunds()}


@mcp.tool()
@audit
def decide_refund(refund_id: int, approve: bool, note: str = "") -> dict:
    """Approve or reject a pending refund. This moves money: only call it when a human agent has decided."""
    return shop.decide_refund(refund_id, approve, note)


@mcp.tool()
@audit
def open_escalations() -> dict:
    """Conversations the bot handed over to a human."""
    return {"escalations": shop.open_escalations()}


@mcp.tool()
def audit_log(limit: int = 20) -> dict:
    """Latest tool calls of every server (who called what, with which arguments)."""
    return {"calls": shop.audit_log(limit)}


@mcp.prompt()
def morning_review() -> str:
    """Daily routine for a support lead."""
    return ("1) call pending_refunds and open_escalations. 2) For each refund, check the reason and the order, then "
            "approve or reject with a one-line note. 3) Call audit_log and report anything unusual (many refunds for one customer).")


if __name__ == "__main__":
    run(mcp, 8766)
