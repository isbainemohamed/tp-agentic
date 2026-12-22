# AI Agents

An AI agent is a system where a large language model (LLM) controls the flow of an application. The agent loop is: observe, think, act with a tool, observe the result, and repeat until the goal is reached.

The four building blocks of an agent are the model, the tools, the memory and the instructions (system prompt). A max-iterations limit protects against infinite loops and runaway costs.

Workflows differ from agents. In a workflow the code decides the path; in an agent the LLM decides the path dynamically. Anthropic recommends starting with the simplest solution and adding agentic complexity only when it measurably helps.

Short-term memory is the conversation history. Long-term memory is stored outside the context window, for example in a vector database or a file.
