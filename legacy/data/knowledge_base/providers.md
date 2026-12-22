# LLM Providers

Closed-model providers include OpenAI (GPT), Anthropic (Claude) and Google (Gemini). Open-weight models such as Llama, Mistral and Qwen can run locally with Ollama, LM Studio or vLLM, or be hosted by Groq, Together and OpenRouter.

Many providers expose an OpenAI-compatible Chat Completions API, so one client with a different base URL works for all of them. Anthropic uses its own Messages API: the system prompt is a separate parameter and tool results are sent as user content blocks.

Tool calling: the model returns a structured request (function name and JSON arguments); the application runs the function and sends the result back. Small local models call tools less reliably, so prefer larger models for agent tasks.
