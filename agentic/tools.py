"""Tools: turn a plain Python function into an LLM-callable tool.

The JSON schema is inferred from type hints, the description from the docstring.
"""
from __future__ import annotations

import inspect
import json
import re
import types
import typing
from dataclasses import dataclass
from typing import Any, Callable

_PRIMS = {int: "integer", float: "number", str: "string", bool: "boolean", dict: "object"}


def _json_type(h: Any) -> dict:
    origin = typing.get_origin(h)
    if origin in (typing.Union, types.UnionType):
        args = [a for a in typing.get_args(h) if a is not type(None)]
        return _json_type(args[0]) if args else {"type": "string"}
    if origin is list or h is list:
        args = typing.get_args(h)
        return {"type": "array", "items": _json_type(args[0]) if args else {"type": "string"}}
    if origin is typing.Literal:
        return {"type": "string", "enum": list(typing.get_args(h))}
    return {"type": _PRIMS.get(h, "string")}


def _arg_docs(doc: str) -> dict[str, str]:
    """Parse Google-style 'Args:' section."""
    out: dict[str, str] = {}
    m = re.search(r"Args?:\n(.*?)(\n\s*\n|\Z)", doc, re.S)
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"\s*(\w+)(?: \(.*?\))?:\s*(.*)", line)
            if mm:
                out[mm.group(1)] = mm.group(2).strip()
    return out


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    fn: Callable

    @property
    def spec(self) -> dict:
        return {"name": self.name, "description": self.description, "parameters": self.parameters}

    def run(self, **kwargs) -> str:
        result = self.fn(**kwargs)
        return result if isinstance(result, str) else json.dumps(result, default=str, ensure_ascii=False)


def tool(fn: Callable | None = None, *, name: str | None = None, description: str | None = None):
    """Decorator. Usage: `@tool` or `@tool(name="x")`."""

    def wrap(f: Callable) -> Tool:
        doc = inspect.getdoc(f) or ""
        hints = typing.get_type_hints(f)
        docs = _arg_docs(doc)
        props, required = {}, []
        for pname, p in inspect.signature(f).parameters.items():
            schema = _json_type(hints.get(pname, str))
            if pname in docs:
                schema["description"] = docs[pname]
            props[pname] = schema
            if p.default is inspect.Parameter.empty:
                required.append(pname)
        summary = doc.split("\n\nArgs")[0].split("\nArgs")[0].strip()
        return Tool(
            name=name or f.__name__,
            description=description or summary or f.__name__,
            parameters={"type": "object", "properties": props, "required": required},
            fn=f,
        )

    return wrap(fn) if fn else wrap


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None):
        self._tools: dict[str, Tool] = {}
        for t in tools or []:
            self.add(t)

    def add(self, t: Tool) -> None:
        self._tools[t.name] = t

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def specs(self) -> list[dict]:
        return [t.spec for t in self._tools.values()]

    def __len__(self) -> int:
        return len(self._tools)

    def names(self) -> list[str]:
        return list(self._tools)


# ---------------------------------------------------------------- built-ins


@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression such as '(12.5 * 4) / 3'.

    Args:
        expression: arithmetic using + - * / ** % and parentheses.
    """
    import ast
    import operator as op

    ops = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
           ast.Pow: op.pow, ast.Mod: op.mod, ast.USub: op.neg}

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.operand))
        raise ValueError("unsupported expression")

    return str(ev(ast.parse(expression, mode="eval").body))  # safe: no eval()


@tool
def get_time(timezone: str = "UTC") -> str:
    """Current date and time.

    Args:
        timezone: IANA timezone name, e.g. 'Europe/Paris'.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo(timezone)).isoformat(timespec="seconds")
