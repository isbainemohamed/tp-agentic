"""NovaShop: the fictional online shop used by every notebook.

`Shop` is a tiny in-memory backend (SQLite, seeded from data/shop/shop.sql).
`shop_tools(shop)` turns its methods into LLM tools.

The business rules live HERE, in code, not in the prompt:
  * identity check: order data is only returned if the e-mail matches the order
  * refunds <= 100 EUR are approved automatically, above that a human must approve
  * only delivered orders inside the 30-day window can be refunded
A prompt can be ignored or talked around; a tool that refuses cannot.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from .tools import Tool, tool

SQL = Path(__file__).resolve().parent.parent / "data" / "shop" / "shop.sql"
TODAY = date(2026, 1, 15)          # fixed "today" so demos and tests are reproducible
RETURN_WINDOW_DAYS = 30
AUTO_REFUND_LIMIT = 100.0          # EUR


class Shop:
    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SQL.read_text(encoding="utf-8"))
        self.escalations: list[str] = []

    # ------------------------------------------------------------ helpers
    def _q(self, sql: str, params: tuple = ()) -> list[dict]:
        return [dict(r) for r in self.db.execute(sql, params).fetchall()]

    def _order(self, order_id: int, email: str) -> dict | None:
        """Return the order only if `email` is the owner's e-mail (identity check)."""
        rows = self._q("SELECT o.*, c.email, c.tier, c.name AS customer FROM orders o "
                       "JOIN customers c ON c.id = o.customer_id WHERE o.id = ?", (order_id,))
        if not rows or rows[0]["email"].lower() != email.strip().lower():
            return None
        return rows[0]

    DENIED = {"error": "No order matches this order number and e-mail. Ask the customer to double-check both."}

    # ------------------------------------------------------------ actions
    def list_orders(self, email: str) -> dict:
        """All orders of a customer (id, product, status). Needs only the e-mail."""
        rows = self._q("SELECT o.id, o.product, o.price, o.status FROM orders o JOIN customers c ON c.id = o.customer_id "
                       "WHERE lower(c.email) = lower(?) ORDER BY o.id", (email.strip(),))
        return {"orders": rows} if rows else {"error": "No orders found for this e-mail."}

    def lookup_order(self, order_id: int, email: str) -> dict:
        o = self._order(order_id, email)
        if not o:
            return self.DENIED
        return {k: o[k] for k in ("id", "product", "price", "status", "placed_on", "delivered_on", "carrier", "tracking", "eta", "tier")}

    def track_package(self, order_id: int, email: str) -> dict:
        o = self._order(order_id, email)
        if not o:
            return self.DENIED
        if o["status"] == "processing":
            return {"status": "processing", "message": "Not shipped yet.", "eta": o["eta"]}
        if o["status"] == "delivered":
            return {"status": "delivered", "delivered_on": o["delivered_on"], "carrier": o["carrier"]}
        return {"status": "in transit", "carrier": o["carrier"], "tracking": o["tracking"], "eta": o["eta"]}

    def check_return_eligibility(self, order_id: int, email: str) -> dict:
        o = self._order(order_id, email)
        if not o:
            return self.DENIED
        if o["status"] != "delivered":
            return {"eligible": False, "reason": f"Order is '{o['status']}', only delivered orders can be returned."}
        days = (TODAY - date.fromisoformat(o["delivered_on"])).days
        if days > RETURN_WINDOW_DAYS:
            return {"eligible": False, "reason": f"Delivered {days} days ago; the window is {RETURN_WINDOW_DAYS} days.",
                    "days_since_delivery": days}
        return {"eligible": True, "days_since_delivery": days, "price": o["price"],
                "free_return_shipping": o["tier"] == "gold",
                "refund_path": "automatic" if o["price"] <= AUTO_REFUND_LIMIT else "needs human approval"}

    def create_refund(self, order_id: int, email: str, reason: str) -> dict:
        check = self.check_return_eligibility(order_id, email)
        if not check.get("eligible"):
            return {"created": False, **check}
        o = self._order(order_id, email)
        status = "approved" if o["price"] <= AUTO_REFUND_LIMIT else "pending_human_approval"
        self.db.execute("INSERT INTO refunds (order_id, amount, reason, status) VALUES (?,?,?,?)",
                        (order_id, o["price"], reason, status))
        self.db.commit()
        msg = ("Refund approved; money arrives in 5-7 business days after we receive the item."
               if status == "approved" else
               "Amount is above 100 EUR: a human agent must approve it. Do NOT promise the refund.")
        return {"created": True, "status": status, "amount": o["price"], "message": msg}

    def cancel_order(self, order_id: int, email: str) -> dict:
        o = self._order(order_id, email)
        if not o:
            return self.DENIED
        if o["status"] != "processing":
            return {"cancelled": False, "reason": f"Order is '{o['status']}'; only 'processing' orders can be cancelled."}
        self.db.execute("UPDATE orders SET status='cancelled' WHERE id=?", (order_id,))
        self.db.commit()
        return {"cancelled": True}

    def create_ticket(self, email: str, topic: str, summary: str) -> dict:
        c = self._q("SELECT id FROM customers WHERE lower(email)=lower(?)", (email,))
        cur = self.db.execute("INSERT INTO tickets (customer_id, topic, summary) VALUES (?,?,?)",
                              (c[0]["id"] if c else None, topic, summary))
        self.db.commit()
        return {"ticket_id": cur.lastrowid, "status": "open"}

    def escalate_to_human(self, reason: str) -> dict:
        self.escalations.append(reason)
        return {"escalated": True, "message": "A human agent will contact the customer within 2 hours."}

    # ------------------------------------------------------------ inspection (for tests / demos)
    def refunds(self) -> list[dict]:
        return self._q("SELECT * FROM refunds")

    def order_status(self, order_id: int) -> str:
        return self._q("SELECT status FROM orders WHERE id=?", (order_id,))[0]["status"]


# ---------------------------------------------------------------------- LLM tools
def shop_tools(shop: Shop, only: list[str] | None = None) -> list[Tool]:
    """The support toolbox, bound to one `Shop`. `only` keeps a subset (for specialist agents)."""

    @tool
    def lookup_order(order_id: int, email: str) -> dict:
        """Get the details and status of an order. Requires the order number AND the e-mail used for the order.

        Args:
            order_id: the order number, e.g. 1001.
            email: e-mail address of the customer who placed the order.
        """
        return shop.lookup_order(order_id, email)

    @tool
    def track_package(order_id: int, email: str) -> dict:
        """Get carrier, tracking number and delivery estimate for an order.

        Args:
            order_id: the order number.
            email: e-mail address of the customer who placed the order.
        """
        return shop.track_package(order_id, email)

    @tool
    def check_return_eligibility(order_id: int, email: str) -> dict:
        """Check whether an order can still be returned or refunded.

        Args:
            order_id: the order number.
            email: e-mail address of the customer who placed the order.
        """
        return shop.check_return_eligibility(order_id, email)

    @tool
    def create_refund(order_id: int, email: str, reason: str) -> dict:
        """Create a refund request for an eligible order. Amounts above 100 EUR are sent to a human for approval.

        Args:
            order_id: the order number.
            email: e-mail address of the customer who placed the order.
            reason: why the customer wants a refund.
        """
        return shop.create_refund(order_id, email, reason)

    @tool
    def cancel_order(order_id: int, email: str) -> dict:
        """Cancel an order that has not shipped yet (status 'processing').

        Args:
            order_id: the order number.
            email: e-mail address of the customer who placed the order.
        """
        return shop.cancel_order(order_id, email)

    @tool
    def create_ticket(email: str, topic: str, summary: str) -> dict:
        """Open a support ticket when the problem cannot be solved in chat.

        Args:
            email: customer e-mail.
            topic: one of shipping, returns, billing, warranty, other.
            summary: short description of the problem.
        """
        return shop.create_ticket(email, topic, summary)

    @tool
    def escalate_to_human(reason: str) -> dict:
        """Hand the conversation to a human agent (angry customer, legal threat, anything you cannot resolve).

        Args:
            reason: why a human is needed.
        """
        return shop.escalate_to_human(reason)

    tools = [lookup_order, track_package, check_return_eligibility, create_refund, cancel_order,
             create_ticket, escalate_to_human]
    return [t for t in tools if only is None or t.name in only]


# ---------------------------------------------------------------------- the assistant itself
SUPPORT_PROMPT = """You are NovaShop's customer-support assistant.
- Be concise, warm and professional. Answer in the customer's language.
- For anything about an order, ask for the order number AND the e-mail used for the order, then use the tools. Never guess order data.
- For policies (shipping, returns, payments, warranty, account, promotions) call search_help_center and answer ONLY from what it returns; cite the article name.
- Never promise a refund above 100 EUR: the tool tells you when a human must approve it.
- If the customer is angry, mentions a lawyer, or you cannot resolve the issue, call escalate_to_human.
- If something is not in the help center and not in the tools, say you don't know."""


def make_support_agent(llm, shop: Shop, index, verbose: bool = False, extra_tools: list[Tool] | None = None):
    """The single-agent chatbot: help-center search (agentic RAG) + shop tools."""
    from .agent import Agent
    from .rag import rag_tool

    search = rag_tool(index, "search_help_center", "Search NovaShop help-center articles (policies for shipping, returns, "
                      "payments, warranty, account, promotions).")
    return Agent(llm, name="support", system=SUPPORT_PROMPT, verbose=verbose, max_iterations=8,
                 tools=[search] + shop_tools(shop) + (extra_tools or []))


def build_index(embedder=None, size: int = 450, overlap: int = 60, store: str | None = None, folder: str | None = None):
    """Chunk + index the help center. Returns (index, chunks).

    store: "memory" (default, hybrid BM25 + vectors in Python) | "weaviate" (local docker) | "azure_search".
    Defaults to $VECTOR_STORE, so every notebook switches database by editing .env only.
    """
    from .rag import build_chunks, get_embedder, load_documents
    from .vectorstores import connect_index, make_vector_index

    import os
    # INDEX_REUSE=1 -> use the index you already uploaded with scripts/ingest.py (fast start, nothing re-embedded)
    if os.getenv("INDEX_REUSE") == "1" and (store or os.getenv("VECTOR_STORE", "memory")) != "memory":
        return connect_index(embedder or get_embedder(), store), []
    # folder to index: argument > $KB_DIR > the built-in NovaShop help center
    kb = Path(folder or os.getenv("KB_DIR") or Path(__file__).resolve().parent.parent / "data" / "shop" / "kb")
    chunks = build_chunks(load_documents(kb), size=size, overlap=overlap)
    return make_vector_index(chunks, embedder or get_embedder(), store), chunks
