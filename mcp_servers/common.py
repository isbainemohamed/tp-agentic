"""Helpers shared by the NovaShop MCP servers."""
import argparse
import functools
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.getenv("NOVASHOP_NO_DOTENV"):   # tests set it, so they never call Azure or read your real keys
    try:                                  # servers are started by Claude Desktop / Cursor / our bridge: load .env ourselves
        from dotenv import load_dotenv
        # override=False: a value given by the client (the "env" block of the Claude Desktop config) beats the file
        load_dotenv(ROOT / ".env", override=False)
    except ImportError:
        pass

from agentic.shop import Shop  # noqa: E402


def make_shop() -> Shop:
    """SHOP_DB=/path/shop.db -> a SQLite file shared by the customer AND the admin server (same orders, same refunds).
    Without SHOP_DB each server has its own private in-memory shop."""
    return Shop(os.getenv("SHOP_DB") or None)


def audited(shop: Shop, actor: str):
    """Decorator: every tool call is written to the `audit` table (who, which tool, which arguments, what came back)."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kw):
            result = fn(*args, **kw)
            shop.log_call(actor, fn.__name__, kw or args, result)
            return result
        return wrapper
    return deco


def kb_dir() -> Path:
    p = Path(os.getenv("KB_DIR") or ROOT / "data" / "shop" / "kb")
    return p if p.is_absolute() or p.exists() else ROOT / p


def run(mcp, default_port: int) -> None:
    """python server.py                         -> stdio (Claude Desktop, Cursor, our MCPConnection)
    python server.py --http [--port 8765]     -> streamable HTTP on localhost (several clients, browsers, remote tools)"""
    ap = argparse.ArgumentParser()
    ap.add_argument("--http", action="store_true")
    ap.add_argument("--port", type=int, default=default_port)
    a = ap.parse_args()
    if a.http:
        mcp.settings.host, mcp.settings.port = "127.0.0.1", a.port      # localhost only: never expose an acting server publicly
        print(f"MCP over HTTP: http://127.0.0.1:{a.port}/mcp", file=sys.stderr)
        mcp.run(transport="streamable-http")
    else:
        mcp.run()
