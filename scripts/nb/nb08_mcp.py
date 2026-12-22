from nb.common import M, C

NAME = "08_mcp"
TITLE = "Step 8 - MCP: publish the tools once, use them everywhere"
GOALS = ["Understand why MCP exists (and see the raw protocol)", "Install and run the NovaShop MCP server locally",
         "Give MCP tools to the agent without changing the agent",
         "Connect a third-party MCP server (filesystem) and plug ours into a desktop AI app"]

CELLS = [
    (M, """## The problem
Today our tools are Python functions glued to **one** agent. If the website bot, the internal agent-assist tool and a desktop AI client all need `lookup_order`, we rewrite the integration three times.

**MCP (Model Context Protocol)** is a standard (JSON-RPC) between an **MCP client** (inside the AI app) and an **MCP server** (your systems). A server publishes:
- **tools** (actions), **resources** (read-only data, like policies), **prompts** (reusable templates).

```
 [ Our Python agent ]──┐                       ┌── tools     lookup_order, list_orders, create_refund ...
 [ Claude Desktop   ]──┼── JSON-RPC / stdio ──►│── resources kb://policies/returns.md
 [ Cursor / VS Code ]──┘     MCP SERVER        └── prompts   support_agent(tone)
```
Think "USB-C for AI tools"."""),
    (M, """## 0. Install it locally (once)
In a terminal, from the project folder:
```bash
bash scripts/install_local.sh            # creates .venv, installs `mcp` and the rest
.venv/bin/python scripts/check_mcp.py    # starts the server, lists tools, calls one
```
On Colab the first cell of `00_setup_colab` already ran `pip install mcp`. Check that the SDK is importable:"""),
    (C, '''import importlib.metadata as md
print("mcp SDK version:", md.version("mcp"))'''),
    (M, "## 1. On the wire: no SDK\nWe start the server as a subprocess and speak JSON-RPC by hand: `initialize`, then `tools/list`. That is all MCP is at its core."),
    (C, '''import sys, json
from agentic.notebook import SHOP_MCP_SERVER
from agentic.mcp_bridge import raw_jsonrpc_handshake
init, tools_reply = raw_jsonrpc_handshake(sys.executable, [str(SHOP_MCP_SERVER)])
print("server:", init["result"]["serverInfo"])
print("tools :", [t["name"] for t in tools_reply["result"]["tools"]])
print("\\nOne tool as the model sees it (name + description + JSON schema):")
print(json.dumps(tools_reply["result"]["tools"][0], indent=2)[:600])'''),
    (M, "## 2. With the SDK: tools, resources, prompts\nThe three things a server can publish, each with a real call."),
    (C, '''from agentic.mcp_bridge import MCPConnection
conn = MCPConnection(sys.executable, [str(SHOP_MCP_SERVER)])
print("TOOLS    :", [t.name for t in conn.list_tools()])
print("RESOURCES:", [str(r.uri) for r in conn.list_resources()])
print("PROMPTS  :", [p.name for p in conn.list_prompts()])'''),
    (C, '''# 1) a TOOL = an action with arguments
print("list_orders  ->", conn.call("list_orders", {"email": "amina@example.com"}))
print("lookup_order ->", conn.call("lookup_order", {"order_id": 1002, "email": "amina@example.com"}))

# The business rule lives in the server: a WRONG e-mail gets nothing, whatever the model says.
print("wrong e-mail ->", conn.call("lookup_order", {"order_id": 1002, "email": "hacker@evil.com"}))'''),
    (C, '''# 2) a RESOURCE = read-only data addressed by a URI
print(conn.read_resource("kb://policies"))
print(conn.read_resource("kb://policies/returns.md")[:300])

# 3) a PROMPT = a reusable template the server owns
print(conn.get_prompt("support_agent", {"tone": "formal"}))'''),
    (M, "## 3. The same agent, tools now coming from MCP\nNo change to the agent code; only where the tools come from. The help-center search is now an MCP tool too, so it uses whichever vector store `.env` selects (memory, Weaviate or Azure AI Search)."),
    (C, '''from agentic import Agent
from agentic.shop import SUPPORT_PROMPT
bot = Agent(llm, name="support", system=SUPPORT_PROMPT, tools=conn.as_tools(), max_iterations=8)
r = bot.run("I'm Yassine, yassine@example.com. When will order 1007 arrive?")
r.show(); print("\\nANSWER:", r.output)'''),
    (C, '''# A question that needs TWO different tools: a policy (search) and the customer's data (database).
r = bot.run("I'm Amina, amina@example.com. Can I still return order 1002, and who pays the return shipping?")
r.show(); print("\\nANSWER:", r.output)'''),
    (M, """## 4. Connect a third-party server (zero code)
The ecosystem already has hundreds of MCP servers. Our bridge speaks to any of them over stdio. Here, the official **filesystem** server (needs Node.js: `npx` downloads it on first use) gives the agent read access to the help-center folder only."""),
    (C, '''import shutil
from agentic.notebook import SHOP_KB
if shutil.which("npx"):
    fs = MCPConnection("npx", ["-y", "@modelcontextprotocol/server-filesystem", str(SHOP_KB)])
    print("filesystem tools:", [t.name for t in fs.list_tools()][:6], "...")
    reader = Agent(llm, name="reader", system="You answer from the files you can read.", tools=fs.as_tools(), max_iterations=6)
    print(reader.run("List the files you can access, then tell me the first line of returns.md.").output)
    fs.close()
else:
    print("Node.js not installed -> skipped. (Install from nodejs.org to try third-party servers.)")'''),
    (M, """## 5. Use OUR server inside Claude Desktop, Cursor or VS Code
Because it is a standard server, no code is needed on the client side. Add this to the app's MCP config (Claude Desktop: *Settings > Developer > Edit config*) with **absolute paths**:
```json
{ "mcpServers": { "novashop": {
    "command": "/ABSOLUTE/PATH/tp-agentic-ai/.venv/bin/python",
    "args": ["/ABSOLUTE/PATH/tp-agentic-ai/mcp_servers/shop_server.py"] } } }
```
Restart the app and ask it: *"List the orders of amina@example.com and tell me whether the oldest can be returned."* You just built a tool that a product you did not write can use. The cell below prints the config with your real paths:"""),
    (C, '''import json
print(json.dumps({"mcpServers": {"novashop": {"command": sys.executable, "args": [str(SHOP_MCP_SERVER)]}}}, indent=2))'''),
    (M, """## 6. What this buys you
- The shop team owns **one** server; the web bot, an internal copilot and any MCP-capable client reuse it.
- Add a tool to the server and every client sees it, **no client change**.
- Access control, logging and rate limits sit in one place.

## 7. Security questions
- Which tool is the riskiest? (`create_refund`) What stops abuse? (rules in `Shop`, not in the prompt)
- A malicious customer pastes instructions in a ticket; the agent reads them through a tool result. This is **prompt injection via tool output**. Which tools should require human confirmation?
- Never expose an MCP server that can act, without authentication, beyond localhost.
- Third-party servers run code on your machine: read what you install, and give the filesystem server only the folder it needs (as we did)."""),
    (C, "conn.close()"),
    (M, """## Exercise
1. `list_orders` already exists. Add a new tool `get_loyalty_points(email)` to `mcp_servers/shop_server.py` (and a method in `Shop`). Re-run section 3: the agent can use it **without touching the agent code**.
2. Ask the agent a question that requires `list_orders` first, then `check_return_eligibility` on each order. How many tool calls does it make?"""),
]
