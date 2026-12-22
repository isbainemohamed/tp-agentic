# MCP servers

Two servers, two privilege levels. Any MCP client can use them: our Python agent, Claude Desktop, Cursor, VS Code, MCP Inspector.

| Server | File | Who gets it | Tools |
|---|---|---|---|
| **customer** | `shop_server.py` | the chatbot | `list_orders`, `lookup_order`, `track_package`, `check_return_eligibility`, `create_refund`, `refund_status`, `cancel_order`, `escalate_to_human`, `search_help_center` |
| **admin** | `admin_server.py` | human support agents only | `pending_refunds`, `decide_refund`, `open_escalations`, `audit_log` |

The bot has **no tool that approves money**: a refund above 100 EUR stays `pending_human_approval` until a human calls `decide_refund`. Every call is written to an `audit` table with the actor name (`customer-bot` / `human-agent`).

## Test locally

```bash
python scripts/check_mcp.py        # with the .venv active (Windows: .venv\Scripts\python.exe scripts\check_mcp.py)
```

It starts both servers on one shared database, creates a 249 EUR refund as the customer, approves it as the human, and prints the audit log.

## Shared data: `SHOP_DB`

Without it, each server has a private in-memory shop. With `SHOP_DB=/path/shop.db`, both servers read and write the same SQLite file (seeded from `data/shop/shop.sql` on first use). Delete the file to reset.

## stdio or HTTP

```bash
.venv/bin/python mcp_servers/shop_server.py            # stdio: the client starts it (default)
.venv/bin/python mcp_servers/shop_server.py --http     # http://127.0.0.1:8765/mcp  (admin: 8766)
```

HTTP servers listen on `127.0.0.1` only. Do not expose a server that can act without authentication.

## What the servers read from `.env`

They load the project `.env` themselves (a client such as Claude Desktop starts them with an almost empty environment). Relevant: `LLM_MODEL` is not needed here, but `AZURE_OPENAI_*` and `EMBEDDING_MODEL` are, because `search_help_center` embeds your questions, plus `VECTOR_STORE`, `KB_DIR`, `INDEX_REUSE`. A value in the client's `env` block wins over `.env`.

## Inspect visually (needs Node)

```bash
npx @modelcontextprotocol/inspector .venv/bin/python mcp_servers/shop_server.py
```

## Use them in Claude Desktop, Cursor, VS Code

Settings > Developer > Edit config. Use ABSOLUTE paths. On Windows the interpreter is `C:\\path\\to\\tp-agentic-ai\\.venv\\Scripts\\python.exe` (double backslashes in JSON), on macOS/Linux `/path/to/tp-agentic-ai/.venv/bin/python`:

```json
{
  "mcpServers": {
    "novashop": {
      "command": "/ABSOLUTE/PATH/tp-agentic-ai/.venv/bin/python",
      "args": ["/ABSOLUTE/PATH/tp-agentic-ai/mcp_servers/shop_server.py"],
      "env": { "SHOP_DB": "/ABSOLUTE/PATH/tp-agentic-ai/shop.db" }
    },
    "novashop-admin": {
      "command": "/ABSOLUTE/PATH/tp-agentic-ai/.venv/bin/python",
      "args": ["/ABSOLUTE/PATH/tp-agentic-ai/mcp_servers/admin_server.py"],
      "env": { "SHOP_DB": "/ABSOLUTE/PATH/tp-agentic-ai/shop.db" }
    }
  }
}
```

Restart the app. Try as the customer: *"I'm Sofia, sofia@example.com. Refund my smart watch, order 1005, it's defective."* Then, as the support lead: *"Review the pending refunds and the audit log."* (Use the `morning_review` prompt.)

Only connect `novashop-admin` to an assistant that a human support lead is using. Never to the customer chatbot.

## Third-party servers (no code)

Notebook 08 also connects the official **filesystem** server via `npx`, to show that the same bridge works with any server.

## Troubleshooting

- *The client shows no tools:* run `.venv/bin/python mcp_servers/shop_server.py` by hand; it should wait silently. Any traceback is the cause.
- *`ModuleNotFoundError: mcp`:* use the project interpreter (`.venv/bin/python -m pip install -r requirements.txt`).
- *`search_help_center` fails:* run `.venv/bin/python scripts/check_azure.py`; the server needs the same embedding settings as the notebooks.
- *Edited a server file:* restart the client or the notebook kernel; servers are long-running processes.
