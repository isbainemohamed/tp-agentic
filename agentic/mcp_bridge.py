"""MCP client bridge: connect to ANY MCP server over stdio and expose its tools as our `Tool`s.

Because every provider adapter in `llm.py` speaks the same `Tool` format, an MCP tool works
unchanged with OpenAI, Claude, Gemini, Ollama...  The MCP session lives on a background
event-loop thread so it works in plain scripts and in Jupyter, with synchronous code.
"""
from __future__ import annotations

import asyncio
import json
import threading
from contextlib import AsyncExitStack

from .tools import Tool


PASS_THROUGH = ("SHOP_DB", "KB_DIR", "VECTOR_STORE", "INDEX_REUSE", "EMBEDDING_MODEL", "NOVASHOP_NO_DOTENV")


def _server_env(extra: dict | None) -> dict:
    """The MCP SDK starts a server with a MINIMAL environment (PATH, HOME...). Forward the few variables our servers
    read (the servers also load .env themselves), plus whatever the caller adds."""
    import os
    env = {k: os.environ[k] for k in PASS_THROUGH if os.environ.get(k)}
    env.update(extra or {})
    return env


class MCPConnection:
    """stdio:  MCPConnection(sys.executable, [server.py], env={"SHOP_DB": "/tmp/shop.db"})
    HTTP :  MCPConnection(url="http://127.0.0.1:8765/mcp")   (server started with --http)"""

    def __init__(self, command: str | None = None, args: list[str] | None = None, env: dict | None = None,
                 url: str | None = None):
        if not command and not url:
            raise ValueError("Give either command+args (stdio) or url (HTTP).")
        self.command, self.args, self.url = command, args or [], url
        self.env = _server_env(env) if command else None
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._stack = AsyncExitStack()
        self.session = None
        self._run(self._connect())

    def _run(self, coro, timeout: float = 60):
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout)

    async def _connect(self):
        from mcp import ClientSession

        if self.url:
            from mcp.client.streamable_http import streamablehttp_client
            read, write, _ = await self._stack.enter_async_context(streamablehttp_client(self.url))
        else:
            from mcp import StdioServerParameters
            from mcp.client.stdio import stdio_client
            params = StdioServerParameters(command=self.command, args=self.args, env=self.env)
            read, write = await self._stack.enter_async_context(stdio_client(params))
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()

    # ---- discovery
    def list_tools(self):
        return self._run(self.session.list_tools()).tools

    def list_resources(self):
        return self._run(self.session.list_resources()).resources

    def list_prompts(self):
        return self._run(self.session.list_prompts()).prompts

    def read_resource(self, uri: str) -> str:
        r = self._run(self.session.read_resource(uri))
        return "\n".join(getattr(c, "text", "") for c in r.contents)

    def get_prompt(self, prompt_name: str, arguments: dict | None = None) -> str:
        r = self._run(self.session.get_prompt(prompt_name, arguments or {}))
        return "\n".join(m.content.text for m in r.messages if hasattr(m.content, "text"))

    # ---- invocation
    def call(self, tool_name: str, arguments: dict | None = None) -> str:
        """arguments is a dict (not **kwargs) so tools may have a parameter called `name`."""
        r = self._run(self.session.call_tool(tool_name, arguments or {}))
        text = "\n".join(c.text for c in r.content if hasattr(c, "text"))
        return f"ERROR: {text}" if r.isError else text

    def as_tools(self, prefix: str = "") -> list[Tool]:
        """Convert every MCP tool into a framework Tool (JSON schema is passed through as-is)."""
        out = []
        for t in self.list_tools():
            def make(tool_name: str):
                return lambda **kw: self.call(tool_name, kw)

            out.append(Tool(prefix + t.name, t.description or t.name, t.inputSchema, make(t.name)))
        return out

    def close(self):
        try:
            self._run(self._stack.aclose(), timeout=10)
        except Exception:
            pass
        self._loop.call_soon_threadsafe(self._loop.stop)


def raw_jsonrpc_handshake(command: str, args: list[str]) -> list[dict]:
    """Teaching helper: speak MCP's JSON-RPC by hand over stdio (no SDK) and return the replies."""
    import subprocess

    p = subprocess.Popen([command, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True)

    def send(obj):
        p.stdin.write(json.dumps(obj) + "\n")
        p.stdin.flush()

    def recv():
        return json.loads(p.stdout.readline())

    replies = []
    send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "tp", "version": "0"}}})
    replies.append(recv())
    send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    replies.append(recv())
    p.terminate()
    return replies
