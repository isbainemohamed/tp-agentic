"""agentic - a small teaching framework: LLM calls, RAG, tools/agents, MCP and multi-agent patterns."""
from .agent import Agent, AgentResult
from .llm import LLM, Message, MockLLM, ToolCall, get_llm, mock_tool_call
from .tools import Tool, ToolRegistry, calculator, get_time, tool

__all__ = ["Agent", "AgentResult", "LLM", "Message", "MockLLM", "ToolCall", "get_llm",
           "mock_tool_call", "Tool", "ToolRegistry", "calculator", "get_time", "tool"]
