# Step-by-step build log

How the project is built, in order. Students can rebuild it by following these steps. Each step has a **checkpoint**.

| Step | Build | File | Checkpoint |
|---|---|---|---|
| 1 | Canonical types: `Message`, `ToolCall`, `LLMResponse`, `LLM` base class | `agentic/llm.py` | `Message("user","hi")` works |
| 2 | `MockLLM`, so everything is testable offline | `agentic/llm.py` | `MockLLM("x").ask("?") == "x"` |
| 3 | OpenAI-compatible adapter + provider table | `agentic/llm.py` | `get_llm("ollama")` builds with no key |
| 4 | Anthropic adapter (system split, content blocks) | `agentic/llm.py` | `test_anthropic_wire_format` |
| 5 | `@tool`: JSON schema from hints and docstring | `agentic/tools.py` | `test_tool_schema_from_hints` |
| 6 | `Agent` loop with errors, limit, memory | `agentic/agent.py` | `test_agent_*` (4 tests) |
| 7 | RAG: chunk -> BM25 -> vector -> hybrid | `agentic/rag.py` | `test_retrieval_quality` hit@3 >= 0.8 |
| 8 | `rag_tool`: retrieval as a tool | `agentic/rag.py` | agent calls `search_docs` |
| 9 | MCP server (tools, resources, prompts) | `mcp_servers/course_server.py` | runs under the MCP inspector |
| 10 | MCP client bridge on an asyncio thread | `agentic/mcp_bridge.py` | `test_mcp_end_to_end` |
| 11 | Six workflow patterns | `agentic/patterns.py` | `test_chain_and_gate` ... |
| 12 | Multi-agent: supervisor, handoff, debate, pipeline | `agentic/multiagent.py` | `test_supervisor_delegates` ... |
| 13 | Notebooks via a builder script | `scripts/build_notebooks.py` | `run_notebooks.py` all OK |

## Tips for rebuilding

1. **Write the test first** for steps 4, 5, 6 and 10. Wire-format bugs are silent otherwise.
2. **Run with `mock` before spending tokens.** If the notebook crashes in mock mode it is your code, not the model.
3. After step 3, call a real model once with a trivial prompt to confirm the key and base URL.

## Bugs we hit while building (good discussion material)

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: mcp.server.fastmcp` | MCP SDK v2 renamed the class | pin `mcp<2` |
| `call() got multiple values for argument 'name'` | The MCP tool has a parameter called `name`, which collided with our method argument | pass arguments as a dict, not `**kwargs` |
| Mock returned `'s'` instead of `'specialist result'` | A bare string was treated as a list of replies and indexed per character | wrap a lone `str` or `Message` in a list |
| Notebook 7 `AttributeError: 'list' has no attribute 'messages'` | A later loop reused the variable `r` | use distinct names; restart and run all before submitting |
