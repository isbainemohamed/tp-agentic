# MCP servers

`shop_server.py` publishes NovaShop's tools once. Any MCP client can use it: our Python agent, Claude Desktop, Cursor, VS Code, MCP Inspector.

## Install and test locally

```bash
bash scripts/install_local.sh          # venv + deps (includes the `mcp` SDK)
.venv/bin/python scripts/check_mcp.py  # starts the server, lists tools, calls one
```

Visual debugger (needs Node):

```bash
npx @modelcontextprotocol/inspector .venv/bin/python mcp_servers/shop_server.py
```

## Plug it into a desktop AI app

Add this to the client's MCP config (Claude Desktop: Settings > Developer > Edit config). Use ABSOLUTE paths:

```json
{
  "mcpServers": {
    "novashop": {
      "command": "/ABSOLUTE/PATH/tp-agentic-ai/.venv/bin/python",
      "args": ["/ABSOLUTE/PATH/tp-agentic-ai/mcp_servers/shop_server.py"]
    }
  }
}
```

Restart the app, then ask: *"List the orders of amina@example.com and tell me if the oldest can be returned."*

## Third-party servers (no code to write)

Notebook 08 also connects to the official **filesystem** and **SQLite** servers via `npx` / `uvx`, to show that the same bridge works with any server.
