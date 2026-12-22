"""Turn LLM text into data your code can trust.

Layers, from cheap to strong:
  1. extractors    xml_tag(), xml_tags(), choice(), number(), bullet_list(), extract_json()   (no LLM, pure Python)
  2. validation    parse_model(text, MyPydanticModel)  -> typed object or a clear error message
  3. self-repair   ask_model(llm, prompt, MyPydanticModel)  -> if parsing/validation fails, show the error to the LLM and retry
  4. native        native_structured(llm, prompt, Model)  -> ask the provider for schema-constrained JSON (when supported)

Rule of thumb: the model proposes, YOUR code validates. Never let unvalidated text reach a tool, a database or a refund.
"""
from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from .llm import LLM
from .patterns import extract_json

try:
    from pydantic import BaseModel, ValidationError
except ImportError as e:  # pragma: no cover
    raise ImportError("Structured outputs need pydantic:  pip install pydantic") from e

T = TypeVar("T", bound=BaseModel)

__all__ = ["BaseModel", "ValidationError", "ParseFailure", "extract_json", "xml_tag", "xml_tags", "choice", "number",
           "bullet_list", "schema_prompt", "parse_model", "ask_model", "native_structured"]


class ParseFailure(Exception):
    """The reply could not be parsed or did not match the schema. `.reply` keeps the raw text for debugging."""

    def __init__(self, message: str, reply: str = ""):
        super().__init__(message)
        self.reply = reply


# ------------------------------------------------------------------ 1. extractors (no LLM)
def xml_tag(text: str, tag: str, default: str | None = None) -> str | None:
    """<answer>42</answer> -> '42'. Takes the LAST occurrence (models often think first, answer last)."""
    found = re.findall(rf"<{tag}>\s*(.*?)\s*</{tag}>", text, re.S | re.I)
    return found[-1].strip() if found else default


def xml_tags(text: str, tags: list[str]) -> dict[str, str | None]:
    """Extract several tags at once: xml_tags(reply, ['reasoning', 'answer'])."""
    return {t: xml_tag(text, t) for t in tags}


def choice(text: str, options: list[str], default: str | None = None) -> str | None:
    """First allowed label found in a chatty reply: 'I think it is Shipping.' -> 'shipping'."""
    low = text.lower()
    hits = [(low.find(o.lower()), o) for o in options if o.lower() in low]
    return min(hits)[1] if hits else default


def number(text: str, default: float | None = None) -> float | None:
    """Last number in the text: 'ANSWER: 1,250.50 EUR' -> 1250.5"""
    nums = re.findall(r"-?\d[\d,]*\.?\d*", text)
    if not nums:
        return default
    try:
        return float(nums[-1].replace(",", ""))
    except ValueError:
        return default


def bullet_list(text: str) -> list[str]:
    """'- a\n* b\n1. c' -> ['a', 'b', 'c']"""
    return [m.group(1).strip() for m in re.finditer(r"^\s*(?:[-*\u2022]|\d+[.)])\s+(.+)$", text, re.M)]


# ------------------------------------------------------------------ 2. validation with Pydantic
def schema_prompt(model: type[BaseModel]) -> str:
    """Instructions + JSON schema to paste into a prompt. Field descriptions become instructions for the LLM."""
    schema = json.dumps(model.model_json_schema(), indent=1, ensure_ascii=False)
    return ("Reply with ONE JSON object only (no prose, no markdown fence) that matches this JSON schema:\n"
            f"{schema}")


def parse_model(text: str, model: type[T]) -> T:
    """Reply text -> validated Pydantic object. Raises ParseFailure with a message an LLM can act on."""
    try:
        data = extract_json(text)
    except (json.JSONDecodeError, ValueError) as e:
        raise ParseFailure(f"The reply is not valid JSON ({e}).", text) from e
    try:
        return model.model_validate(data)
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(map(str, err['loc'])) or 'object'}: {err['msg']}" for err in e.errors())
        raise ParseFailure(f"The JSON does not match the schema: {problems}", text) from e


# ------------------------------------------------------------------ 3. self-repair loop
def ask_model(llm: LLM, prompt: str, model: type[T], retries: int = 2, system: str | None = None,
              fallback: T | None = None, trace: list | None = None) -> T:
    """Ask for a structured answer; on failure show the error to the LLM and retry.

    fallback: returned (instead of raising) when every attempt fails. `trace` collects (attempt, ok, error) tuples.
    """
    full = f"{prompt}\n\n{schema_prompt(model)}"
    last: ParseFailure | None = None
    for attempt in range(retries + 1):
        reply = llm.ask(full, system=system)
        try:
            obj = parse_model(reply, model)
            if trace is not None:
                trace.append((attempt, True, ""))
            return obj
        except ParseFailure as e:
            last = e
            if trace is not None:
                trace.append((attempt, False, str(e)))
            full = (f"{prompt}\n\nYour previous reply was rejected: {e}\nPrevious reply:\n{e.reply[:500]}\n\n"
                    f"Fix it.\n{schema_prompt(model)}")
    if fallback is not None:
        return fallback
    raise last  # type: ignore[misc]


# ------------------------------------------------------------------ 4. provider-native structured output
def native_structured(llm: LLM, prompt: str, model: type[T]) -> T:
    """Ask the provider to CONSTRAIN decoding to the schema (OpenAI / Azure / Gemini / Groq compatible 'json_schema').

    Strongest guarantee when available. Falls back to ask_model() for providers or models that do not support it.
    """
    client = getattr(llm, "client", None)
    name = getattr(llm, "model", None)
    if client is None or name is None or not hasattr(client, "chat"):
        return ask_model(llm, prompt, model)
    try:
        r = client.chat.completions.create(
            model=name, messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_schema", "json_schema": {"name": model.__name__, "strict": False,
                                                                     "schema": model.model_json_schema()}})
        return parse_model(r.choices[0].message.content or "", model)
    except Exception:  # noqa: BLE001 - unsupported provider/model, or filtered: use the portable path
        return ask_model(llm, prompt, model)
