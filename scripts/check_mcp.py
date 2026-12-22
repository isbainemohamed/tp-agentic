"""Smoke test: start the NovaShop MCP server locally, list its tools and call one.  python scripts/check_mcp.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentic.mcp_bridge import MCPConnection  # noqa: E402

conn = MCPConnection(sys.executable, [str(ROOT / "mcp_servers" / "shop_server.py")])
print("tools    :", [t.name for t in conn.list_tools()])
print("resources:", [str(r.uri) for r in conn.list_resources()])
print("prompts  :", [p.name for p in conn.list_prompts()])
print("call     :", conn.call("list_orders", {"email": "amina@example.com"}))
conn.close()
print("\nMCP server OK")
