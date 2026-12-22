"""Smoke test of BOTH NovaShop MCP servers on one shared database.   python scripts/check_mcp.py

Shows the whole story: the customer bot asks for a 249 EUR refund, cannot approve it, and a human does it through
the admin server. Everything lands in the audit log.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentic.mcp_bridge import MCPConnection  # noqa: E402

db = str(Path(tempfile.mkdtemp()) / "shop.db")       # fresh shared database for this test
env = {"SHOP_DB": db}
customer = MCPConnection(sys.executable, [str(ROOT / "mcp_servers" / "shop_server.py")], env=env)
admin = MCPConnection(sys.executable, [str(ROOT / "mcp_servers" / "admin_server.py")], env=env)

print("customer tools:", sorted(t.name for t in customer.list_tools()))
print("admin tools   :", sorted(t.name for t in admin.list_tools()))
assert "decide_refund" not in {t.name for t in customer.list_tools()}, "customer bot must NOT be able to approve refunds"
print("  -> the customer bot has no tool that approves money\n")

print("1) customer asks for a refund of the 249 EUR smart watch (order 1005):")
print("  ", customer.call("create_refund", {"order_id": 1005, "email": "sofia@example.com", "reason": "battery dies"}))

print("2) a human sees it in the admin server:")
pending = json.loads(admin.call("pending_refunds"))["pending"]
print("  ", pending)
assert pending, "the 249 EUR refund should be waiting for approval"

print("3) the human approves it:")
rid = pending[0]["refund_id"]
print("  ", admin.call("decide_refund", {"refund_id": rid, "approve": True, "note": "defect confirmed"}))

print("4) the customer asks where the refund is:")
print("  ", customer.call("refund_status", {"order_id": 1005, "email": "sofia@example.com"}))

print("5) audit log (who did what):")
for row in json.loads(admin.call("audit_log", {"limit": 6}))["calls"]:
    print(f"   {row['actor']:13} {row['tool']:16} {row['args'][:60]}")

customer.close()
admin.close()
print("\nBoth MCP servers OK")
