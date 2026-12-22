# Providers

## Matrix

| Spec prefix | Adapter | Key env var | Default model | Notes |
|---|---|---|---|---|
| `openai` | OpenAI-compat | `OPENAI_API_KEY` | gpt-4o-mini | |
| `anthropic` | Anthropic native | `ANTHROPIC_API_KEY` | claude-sonnet-5-5 | own wire format |
| `gemini` | OpenAI-compat | `GEMINI_API_KEY` | gemini-2.5-flash | free tier at Google AI Studio |
| `ollama` | OpenAI-compat | none | llama3.1 | local, `ollama pull <model>` |
| `groq` | OpenAI-compat | `GROQ_API_KEY` | llama-3.3-70b-versatile | free tier, fast |
| `openrouter` | OpenAI-compat | `OPENROUTER_API_KEY` | llama-3.3-70b-instruct | one key, many models |
| `mistral` | OpenAI-compat | `MISTRAL_API_KEY` | mistral-small-latest | |
| `together` | OpenAI-compat | `TOGETHER_API_KEY` | Llama-3.3-70B-Instruct-Turbo | |
| `lmstudio` | OpenAI-compat | none | local-model | GUI for local models |
| `vllm` | OpenAI-compat | none | local-model | self-hosted server |
| `mock` | scripted | none | n/a | offline tests |

Spec format: `provider:model`, for example `openrouter:deepseek/deepseek-chat`. Everything after the first colon is the model name.
Override a base URL with `<PROVIDER>_BASE_URL`, for example `OLLAMA_BASE_URL=http://192.168.1.20:11434/v1`.

## Adding a provider

If it has an OpenAI-compatible endpoint, add one row in `agentic/llm.py`:

```python
OPENAI_COMPATIBLE["deepseek"] = ("https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", "deepseek-chat")
```

Otherwise subclass `LLM` and implement `chat()`. You must translate to and from the canonical `Message` / `ToolCall` types, and report tool calls as `ToolCall(id, name, arguments_dict)`.

## Wire format differences

| Concept | OpenAI-style | Anthropic |
|---|---|---|
| System prompt | message with role `system` | top-level `system` parameter |
| Tool definition | `{"type":"function","function":{name,description,parameters}}` | `{name, description, input_schema}` |
| Model asks for a tool | `message.tool_calls[].function.arguments` (a JSON **string**) | content block `tool_use` with `input` (a dict) |
| Tool result | message role `tool` + `tool_call_id` | block `tool_result` inside a **user** message |
| `max_tokens` | optional | required |

## Choosing models for a class

- **No budget:** Ollama with `llama3.1:8b` or `qwen2.5:7b`, or Gemini / Groq free tiers. Expect weaker tool use and more mock-like errors in notebooks 6 to 8.
- **Small budget:** `gpt-4o-mini`, `gemini-2.5-flash` or a Claude small model. A full run of all notebooks is a few cents to a dollar.
- Rate limits on free tiers can break the parallel cells (notebook 6). Reduce `workers` or run those cells once.
