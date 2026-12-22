"""Provider-agnostic LLM layer.

One canonical message format (`Message`) and one interface (`LLM.chat`).
Adapters translate to/from each vendor's wire format:

* Azure AI Foundry   -> any model deployed in your Foundry / Azure OpenAI resource (default for this course)
* OpenAI-compatible  -> OpenAI, Gemini, Ollama, Groq, OpenRouter (free models!), GitHub Models, Cerebras, Mistral, vLLM...
* FallbackLLM        -> "groq,openrouter,ollama": try each in turn (great for rate-limited free tiers)
* Anthropic native   -> Claude
* Mock               -> scripted, offline (tests and classroom without API keys)

Model specs are strings: "provider:model", e.g. "azure:my-deployment", "openai:gpt-4o-mini",
"anthropic:claude-sonnet-5-5", "gemini:gemini-2.5-flash", "ollama:llama3.1".
"""
from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable
from pathlib import Path
import os
import sys

# --------------------------------------------------------------------------
# Canonical types
# --------------------------------------------------------------------------


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class Message:
    role: str  # system | user | assistant | tool
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None  # for role == "tool"
    name: str | None = None  # tool name for role == "tool"


@dataclass
class LLMResponse:
    message: Message
    usage: dict = field(default_factory=dict)

    @property
    def text(self) -> str:
        return self.message.content

    @property
    def tool_calls(self) -> list[ToolCall]:
        return self.message.tool_calls


class LLM(ABC):
    spec: str = "unknown"

    @abstractmethod
    def chat(
        self,
        messages: list[Message],
        tools: list[dict] | None = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        """`tools` is a list of {"name","description","parameters"(JSON schema)}."""

    def ask(self, prompt: str, system: str | None = None, **kw) -> str:
        """Convenience: single-turn text in, text out."""
        msgs = ([Message("system", system)] if system else []) + [Message("user", prompt)]
        return self.chat(msgs, **kw).text


# --------------------------------------------------------------------------
# OpenAI-compatible adapter
# --------------------------------------------------------------------------

# name -> (base_url, api-key env var, default model)
OPENAI_COMPATIBLE: dict[str, tuple[str | None, str, str]] = {
    "openai": (None, "OPENAI_API_KEY", "gpt-4o-mini"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY", "gemini-2.5-flash"),
    "ollama": ("http://localhost:11434/v1", "OLLAMA_API_KEY", "llama3.1"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "llama-3.3-70b-versatile"),
    # OpenRouter: one key, hundreds of models. Model ids ending in ":free" cost nothing (rate-limited).
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "meta-llama/llama-3.3-70b-instruct:free"),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY", "mistral-small-latest"),
    "together": ("https://api.together.xyz/v1", "TOGETHER_API_KEY", "meta-llama/Llama-3.3-70B-Instruct-Turbo"),
    # More free tiers that work well for students:
    "github": ("https://models.github.ai/inference", "GITHUB_TOKEN", "openai/gpt-4o-mini"),   # free with any GitHub account
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY", "llama-3.3-70b"),            # very fast, free tier
    "lmstudio": ("http://localhost:1234/v1", "LMSTUDIO_API_KEY", "local-model"),
    "vllm": ("http://localhost:8000/v1", "VLLM_API_KEY", "local-model"),
}
LOCAL_PROVIDERS = {"ollama", "lmstudio", "vllm"}  # no real key needed

# What a student can use WITHOUT paying. Limits change often: check the provider's page.
# provider -> (where to get a key, one-line note)
FREE_PROVIDERS: dict[str, tuple[str, str]] = {
    "openrouter": ("https://openrouter.ai/keys", "Models ending in ':free' (Llama, Qwen, DeepSeek, Gemma...). ~20 req/min, daily cap."),
    "gemini":     ("https://aistudio.google.com/apikey", "Free tier on Gemini Flash models. Generous for a class."),
    "groq":       ("https://console.groq.com/keys", "Free tier, extremely fast Llama / Qwen models."),
    "github":     ("https://github.com/settings/tokens", "GitHub Models: use a GitHub token (no card). Low daily request cap."),
    "cerebras":   ("https://cloud.cerebras.ai", "Free tier, very fast Llama models."),
    "mistral":    ("https://console.mistral.ai", "Free 'Experiment' plan, rate-limited."),
    "ollama":     ("https://ollama.com/download", "100% local and free: `ollama pull qwen2.5:7b` (needs ~8 GB RAM)."),
}

# Fallback order used when no LLM_MODEL is set: first provider whose key exists wins.
AUTO_ORDER = [("azure", "AZURE_OPENAI_API_KEY"), ("anthropic", "ANTHROPIC_API_KEY"), ("openai", "OPENAI_API_KEY"),
              ("openrouter", "OPENROUTER_API_KEY"), ("gemini", "GEMINI_API_KEY"), ("groq", "GROQ_API_KEY"),
              ("github", "GITHUB_TOKEN"), ("cerebras", "CEREBRAS_API_KEY"), ("mistral", "MISTRAL_API_KEY")]


def list_providers() -> None:
    """Print every provider, whether its key is configured, and where to get a free one."""
    print(f"{'provider':11} {'key set?':9} free tier / notes")
    for p in FREE_PROVIDERS:
        env = OPENAI_COMPATIBLE[p][1]
        ok = "local" if p in LOCAL_PROVIDERS else ("yes" if os.getenv(env) else "no")
        print(f"{p:11} {ok:9} {FREE_PROVIDERS[p][1]}\n{'':21}-> {FREE_PROVIDERS[p][0]}")


def list_openrouter_free(limit: int = 15) -> list[str]:
    """Ask OpenRouter which models are free RIGHT NOW (ids change often). No API key required."""
    import urllib.request
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=15) as r:
        data = json.load(r)["data"]
    free = [m["id"] for m in data if str(m.get("pricing", {}).get("prompt")) in ("0", "0.0")]
    return free[:limit]


def openai_client(provider: str, embedding: bool = False):
    """Build an `openai.OpenAI` client for any OpenAI-compatible provider."""
    from openai import OpenAI  # lazy import

    if provider == "azure":
        base, key = azure_settings(embedding)
        return OpenAI(api_key=key, base_url=base)
    base_url, key_env, _ = OPENAI_COMPATIBLE[provider]
    base_url = os.getenv(f"{provider.upper()}_BASE_URL", base_url)
    key = os.getenv(key_env) or ("not-needed" if provider in LOCAL_PROVIDERS else None)
    if key is None:
        raise RuntimeError(f"Missing {key_env}. Put it in your .env file.")
    return OpenAI(api_key=key, base_url=base_url)


class OpenAICompatLLM(LLM):
    def __init__(self, provider: str, model: str | None = None):
        self.provider = provider
        self.model = model or OPENAI_COMPATIBLE[provider][2]
        self.spec = f"{provider}:{self.model}"
        self.client = openai_client(provider)

    def _create(self, kw: dict):
        # Free tiers rate-limit (HTTP 429) often: wait and retry a few times before giving up.
        import time
        for attempt in range(4):
            try:
                return self.client.chat.completions.create(**kw)
            except Exception as e:
                if "429" in str(e) and attempt < 3:
                    time.sleep(2 ** attempt * 2)
                    continue
                raise

    @staticmethod
    def to_wire(messages: list[Message]) -> list[dict]:
        out: list[dict] = []
        for m in messages:
            if m.role == "tool":
                out.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content})
            elif m.role == "assistant" and m.tool_calls:
                out.append({
                    "role": "assistant",
                    "content": m.content or None,
                    "tool_calls": [
                        {"id": tc.id, "type": "function",
                         "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)}}
                        for tc in m.tool_calls
                    ],
                })
            else:
                out.append({"role": m.role, "content": m.content})
        return out

    def chat(self, messages, tools=None, temperature=0.0, max_tokens=2048) -> LLMResponse:
        kw: dict[str, Any] = dict(model=self.model, messages=self.to_wire(messages),
                                  temperature=temperature, max_tokens=max_tokens)
        if tools:
            kw["tools"] = [{"type": "function", "function": t} for t in tools]
        r = self._create(kw)
        msg = r.choices[0].message
        calls = []
        for i, tc in enumerate(msg.tool_calls or []):
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(tc.id or f"call_{i}", tc.function.name, args))
        usage = {}
        if r.usage:
            usage = {"input": r.usage.prompt_tokens, "output": r.usage.completion_tokens}
        return LLMResponse(Message("assistant", msg.content or "", calls), usage)


# --------------------------------------------------------------------------
# Azure AI Foundry adapter
# --------------------------------------------------------------------------


ROOT = Path(__file__).resolve().parent.parent
if not os.getenv("NOVASHOP_NO_DOTENV"):       # the test-suite sets it: tests must never read your real keys / settings
    try:
        from dotenv import dotenv_values

        # Fill variables that are UNSET or EMPTY (an IDE/shell often exports empty ones), but never replace a value that
        # was set on purpose: `LLM_MODEL=mock python ...` must beat the LLM_MODEL=azure written in .env.
        for _k, _v in dotenv_values(ROOT / ".env").items():
            if _v is not None and not os.environ.get(_k):
                os.environ[_k] = _v
    except ImportError:
        pass


def _clean(v: str | None) -> str:
    return (v or "").strip().strip('"').strip("'").strip()


def azure_settings(embedding: bool = False) -> tuple[str, str]:
    """(base_url, api_key) for a Foundry / Azure OpenAI resource, via the OpenAI-compatible /openai/v1 route.

    Forgiving: trims quotes/spaces and keeps only scheme + host of the endpoint, so a pasted Foundry *project* URL
    (https://x.services.ai.azure.com/api/projects/p) or a full /openai/... URL still works.
    embedding=True uses AZURE_OPENAI_EMBEDDING_ENDPOINT / _KEY when the embedding model lives in ANOTHER resource.
    """
    from urllib.parse import urlparse

    endpoint, key = _clean(os.getenv("AZURE_OPENAI_ENDPOINT")), _clean(os.getenv("AZURE_OPENAI_API_KEY"))
    if embedding:
        endpoint = _clean(os.getenv("AZURE_OPENAI_EMBEDDING_ENDPOINT")) or endpoint
        key = _clean(os.getenv("AZURE_OPENAI_EMBEDDING_KEY")) or key
    missing = [n for n, v in (("AZURE_OPENAI_ENDPOINT", endpoint), ("AZURE_OPENAI_API_KEY", key)) if not v]
    if missing:
        raise RuntimeError(f"Empty or missing: {', '.join(missing)}  (read from {ROOT / '.env'}; "
                           f".env exists: {(ROOT / '.env').exists()}). Check spelling and that the line has a value.")
    if os.getenv("AZURE_OPENAI_BASE_URL") and not embedding:
        return _clean(os.getenv("AZURE_OPENAI_BASE_URL")), key
    u = urlparse(endpoint if "://" in endpoint else "https://" + endpoint)
    return f"{u.scheme}://{u.netloc}/openai/v1/", key


class AzureFoundryLLM(OpenAICompatLLM):
    """A model *deployment* in Azure AI Foundry. `model` = the deployment name you chose in the portal.

    Reasoning models (o-series, gpt-5...) reject `temperature` / `max_tokens`; we detect that
    on the first call and transparently retry with the parameters they accept.
    """

    def __init__(self, deployment: str | None = None):
        self.provider = "azure"
        self.model = deployment or os.getenv("AZURE_OPENAI_DEPLOYMENT") or ""
        if not self.model:
            raise RuntimeError("Missing AZURE_OPENAI_DEPLOYMENT (your deployment name). Put it in your .env file.")
        self.spec = f"azure:{self.model}"
        self.client = openai_client("azure")
        self._reasoning = False

    def chat(self, messages, tools=None, temperature=0.0, max_tokens=2048) -> LLMResponse:
        """Azure filters some prompts (jailbreak / injection examples, violence...). Return a visible refusal instead of
        crashing the notebook: the filter is a useful second line of defence, never a replacement for rules in code."""
        try:
            return super().chat(messages, tools=tools, temperature=temperature, max_tokens=max_tokens)
        except Exception as e:  # noqa: BLE001
            if "content management policy" in str(e) or "content_filter" in str(e):
                return LLMResponse(Message("assistant", "[Blocked by Azure's content filter: the provider refused this prompt.]"), {})
            raise

    @staticmethod
    def _adapt(kw: dict) -> dict:
        kw = dict(kw)
        kw.pop("temperature", None)
        kw["max_completion_tokens"] = kw.pop("max_tokens", 2048) * 4  # reasoning tokens count too
        return kw

    def _create(self, kw: dict):
        if self._reasoning:
            kw = self._adapt(kw)
        try:
            return self.client.chat.completions.create(**kw)
        except Exception as e:
            if not self._reasoning and any(w in str(e) for w in ("max_tokens", "temperature", "max_completion_tokens")):
                self._reasoning = True
                return self.client.chat.completions.create(**self._adapt(kw))
            raise


# --------------------------------------------------------------------------
# Anthropic adapter
# --------------------------------------------------------------------------


class AnthropicLLM(LLM):
    def __init__(self, model: str | None = None):
        import anthropic  # lazy import

        self.model = model or "claude-sonnet-5-5"
        self.spec = f"anthropic:{self.model}"
        key = os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("Missing ANTHROPIC_API_KEY. Put it in your .env file.")
        self.client = anthropic.Anthropic(api_key=key)

    @staticmethod
    def to_wire(messages: list[Message]) -> tuple[str, list[dict]]:
        """Anthropic: system is a separate param; tool results live in *user* turns."""
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        out: list[dict] = []
        for m in messages:
            if m.role == "system":
                continue
            if m.role == "tool":
                block = {"type": "tool_result", "tool_use_id": m.tool_call_id, "content": m.content}
                if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list) \
                        and out[-1]["content"][0].get("type") == "tool_result":
                    out[-1]["content"].append(block)  # merge consecutive tool results
                else:
                    out.append({"role": "user", "content": [block]})
            elif m.role == "assistant" and m.tool_calls:
                blocks: list[dict] = []
                if m.content:
                    blocks.append({"type": "text", "text": m.content})
                blocks += [{"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.arguments}
                           for tc in m.tool_calls]
                out.append({"role": "assistant", "content": blocks})
            else:
                out.append({"role": m.role, "content": m.content})
        return system, out

    def chat(self, messages, tools=None, temperature=0.0, max_tokens=2048) -> LLMResponse:
        system, wire = self.to_wire(messages)
        kw: dict[str, Any] = dict(model=self.model, messages=wire, max_tokens=max_tokens,
                                  temperature=temperature)
        if system:
            kw["system"] = system
        if tools:
            kw["tools"] = [{"name": t["name"], "description": t["description"],
                            "input_schema": t["parameters"]} for t in tools]
        r = self.client.messages.create(**kw)
        text = "".join(b.text for b in r.content if b.type == "text")
        calls = [ToolCall(b.id, b.name, dict(b.input)) for b in r.content if b.type == "tool_use"]
        usage = {"input": r.usage.input_tokens, "output": r.usage.output_tokens}
        return LLMResponse(Message("assistant", text, calls), usage)


# --------------------------------------------------------------------------
# Usage counter (wraps any LLM) - used to compare cost of workflow vs agent vs multi-agent
# --------------------------------------------------------------------------


class CountingLLM(LLM):
    """Wrap an LLM and count calls and tokens. Share ONE counter across agents to measure a whole system."""

    def __init__(self, inner: LLM, counter: dict | None = None):
        self.inner, self.spec = inner, inner.spec
        self.counter = counter if counter is not None else {"calls": 0, "input": 0, "output": 0}

    def chat(self, messages, tools=None, temperature=0.0, max_tokens=2048) -> LLMResponse:
        r = self.inner.chat(messages, tools=tools, temperature=temperature, max_tokens=max_tokens)
        self.counter["calls"] += 1
        self.counter["input"] += r.usage.get("input", 0)
        self.counter["output"] += r.usage.get("output", 0)
        return r

    def reset(self) -> None:
        self.counter.update(calls=0, input=0, output=0)


# --------------------------------------------------------------------------
# Mock adapter (offline)
# --------------------------------------------------------------------------


class MockLLM(LLM):
    """Scripted LLM for tests / no-API-key classrooms.

    `script` is either a list of replies (str | Message, consumed in order)
    or a callable (messages, tools) -> str | Message.
    """

    def __init__(self, script: list | Callable | None = None):
        self.spec = "mock:scripted"
        self.script = [script] if isinstance(script, (str, Message)) else (script if script is not None else [])
        self.calls: list[list[Message]] = []
        self._i = 0

    def chat(self, messages, tools=None, temperature=0.0, max_tokens=2048) -> LLMResponse:
        self.calls.append(list(messages))
        if callable(self.script):
            reply = self.script(messages, tools)
        else:
            if self.script:
                reply = self.script[min(self._i, len(self.script) - 1)]
                self._i += 1
            else:
                reply = _dry_run_reply(messages)
        if isinstance(reply, str):
            reply = Message("assistant", reply)
        return LLMResponse(reply, {"input": 0, "output": 0})


def _dry_run_reply(messages: list[Message]) -> str:
    """Heuristic replies so every notebook can run end-to-end with LLM_MODEL=mock (CI / no key)."""
    last = next((m.content for m in reversed(messages) if m.role in ("user", "tool")), "")
    if "Reply with JSON only" in last:
        return '{"intent": "shipping", "order_id": 1002, "sentiment": "negative", "urgent": true}'
    if "JSON list" in last:
        return '["Research the topic", "Write a short summary"]'
    if "Evaluate strictly" in last:
        return "PASS"
    if "Classify the request" in last:
        return last.split("from:")[1].split(".")[0].split(",")[0].strip()
    return "[mock] " + last.strip().replace("\n", " ")[:80]


def mock_tool_call(name: str, _id: str = "c1", text: str = "", **arguments) -> Message:
    """Helper to script an assistant turn that calls a tool."""
    return Message("assistant", text, [ToolCall(_id, name, arguments)])


# --------------------------------------------------------------------------
# Factory
# --------------------------------------------------------------------------


class FallbackLLM(LLM):
    """Try several models in order; move to the next one on any error (rate limit, quota, outage).

    Perfect for free tiers:  get_llm("openrouter:qwen/qwen3-coder:free,groq,gemini")
    """

    def __init__(self, llms: list[LLM]):
        self.llms = llms
        self.spec = "fallback[" + " > ".join(l.spec for l in llms) + "]"
        self.last_used = llms[0].spec

    def chat(self, messages, tools=None, temperature=0.0, max_tokens=2048) -> LLMResponse:
        last_err: Exception | None = None
        for llm in self.llms:
            try:
                r = llm.chat(messages, tools=tools, temperature=temperature, max_tokens=max_tokens)
                self.last_used = llm.spec
                return r
            except Exception as e:  # noqa: BLE001
                last_err = e
        raise RuntimeError(f"All providers failed. Last error: {last_err}")


def get_llm(spec: str | None = None) -> LLM:
    """get_llm("openai:gpt-4o-mini") | get_llm("openrouter:deepseek/deepseek-r1:free") | get_llm() (auto-detect).

    A comma-separated spec builds a fallback chain: "groq,openrouter,ollama".
    Auto-detect order: $LLM_MODEL, then the first API key found (see AUTO_ORDER), then local Ollama.
    """
    spec = spec or os.getenv("LLM_MODEL")
    if spec and "," in spec:
        return FallbackLLM([get_llm(s.strip()) for s in spec.split(",") if s.strip()])
    if not spec:
        spec = next((p for p, env in AUTO_ORDER if os.getenv(env)), "ollama")
    provider, _, model = spec.partition(":")
    provider = provider.lower()
    if provider == "mock":
        return MockLLM()
    if provider == "azure":
        return AzureFoundryLLM(model or None)
    if provider == "anthropic":
        return AnthropicLLM(model or None)
    if provider in OPENAI_COMPATIBLE:
        return OpenAICompatLLM(provider, model or None)
    raise ValueError(f"Unknown provider '{provider}'. Known: azure, anthropic, mock, {', '.join(OPENAI_COMPATIBLE)}")
