# Model Context Protocol (MCP)

MCP is an open protocol that standardizes how applications give context and tools to LLMs. It is often described as USB-C for AI: write a tool server once, and any MCP-compatible client can use it.

Architecture: a host application contains an MCP client, which connects to one or more MCP servers. Messages use JSON-RPC 2.0. The common transports are stdio for local servers and streamable HTTP for remote servers.

A server exposes three primitives: tools (functions the model calls), resources (read-only data identified by URIs) and prompts (reusable templates). The connection starts with an initialize handshake, then the client lists tools and calls them.

Security: servers should validate inputs, block path traversal, and use least privilege. Clients should ask the user before running sensitive tools.
