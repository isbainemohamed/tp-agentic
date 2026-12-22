"""Tokens, context windows and money: the numbers behind every design decision.

Prices change often and differ per provider and contract: the table below is an ILLUSTRATIVE snapshot (EUR per 1M tokens)
meant for relative comparisons. Check your provider's price page, then override with `PRICES["my-model"] = (in, out)`.
"""
from __future__ import annotations

# model family -> (EUR per 1M input tokens, EUR per 1M output tokens, context window in tokens)
# Illustrative values for teaching. Free tiers cost 0 but are rate limited.
PRICES: dict[str, tuple[float, float, int]] = {
    "gpt-4.1-mini": (0.37, 1.48, 1_000_000),
    "gpt-4.1": (1.85, 7.40, 1_000_000),
    "gpt-4o-mini": (0.14, 0.55, 128_000),
    "gpt-4o": (2.30, 9.20, 128_000),
    "claude-sonnet": (2.80, 14.00, 200_000),
    "gemini-2.5-flash": (0.28, 2.30, 1_000_000),
    "llama-3.3-70b": (0.55, 0.75, 128_000),
    "free-tier": (0.0, 0.0, 128_000),
}
DEFAULT_WINDOW = 128_000


def lookup(model: str) -> tuple[float, float, int]:
    """Best match by substring: lookup('azure:gpt-4.1-mini') -> the gpt-4.1-mini row. Unknown or ':free' models -> free-tier."""
    m = model.lower()
    if m.endswith(":free") or m.startswith(("ollama", "mock")):
        return PRICES["free-tier"]
    best = max((k for k in PRICES if k in m), key=len, default=None)
    return PRICES[best] if best else PRICES["free-tier"]


def cost(model: str, input_tokens: int, output_tokens: int = 0) -> float:
    """EUR for one call."""
    pin, pout, _ = lookup(model)
    return input_tokens * pin / 1e6 + output_tokens * pout / 1e6


def window(model: str) -> int:
    return lookup(model)[2]


def monthly(model: str, input_tokens: int, output_tokens: int, calls_per_month: int) -> float:
    return cost(model, input_tokens, output_tokens) * calls_per_month


def count_tokens(text: str, model: str = "gpt-4o") -> tuple[int, str]:
    """(tokens, method). Exact with `tiktoken` when installed, else the 4-characters-per-token rule of thumb."""
    try:
        import tiktoken
        try:
            enc = tiktoken.encoding_for_model(model.split(":")[-1])
        except KeyError:
            enc = tiktoken.get_encoding("o200k_base")
        return len(enc.encode(text)), "tiktoken (exact for OpenAI models)"
    except Exception:  # noqa: BLE001
        return max(1, len(text) // 4), "estimate: 4 characters per token"


def context_report(model: str, parts: dict[str, str], reserve_output: int = 1024) -> list[tuple[str, int, float]]:
    """How much of the context window each part takes. parts = {"system": "...", "history": "...", "documents": "..."}.
    Returns [(name, tokens, percent_of_window)] and a final TOTAL row (including the space reserved for the answer)."""
    win = window(model)
    rows = [(n, count_tokens(t, model)[0]) for n, t in parts.items()]
    rows.append(("reserved for the answer", reserve_output))
    total = sum(t for _, t in rows)
    out = [(n, t, 100 * t / win) for n, t in rows]
    out.append(("TOTAL", total, 100 * total / win))
    return out


def print_context_report(model: str, parts: dict[str, str], reserve_output: int = 1024) -> None:
    win = window(model)
    print(f"context window of {model}: {win:,} tokens")
    for name, t, pct in context_report(model, parts, reserve_output):
        bar = "#" * min(40, int(pct * 40 / 100 + (1 if t and pct > 0 else 0)))
        print(f"  {name:26} {t:>9,} tokens  {pct:6.2f}%  {bar}")
