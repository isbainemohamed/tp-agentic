"""The agent loop: LLM + tools + memory, repeated until the model stops calling tools."""
from __future__ import annotations

from dataclasses import dataclass, field

from .llm import LLM, Message
from .tools import Tool, ToolRegistry


@dataclass
class Step:
    kind: str  # "tool_call" | "tool_result" | "final"
    content: str
    name: str | None = None


@dataclass
class AgentResult:
    output: str
    steps: list[Step] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    iterations: int = 0
    stopped_by_limit: bool = False

    def show(self) -> None:
        for s in self.steps:
            tag = {"tool_call": "🔧 CALL  ", "tool_result": "📥 RESULT", "final": "✅ FINAL "}[s.kind]
            label = f"{s.name}: " if s.name else ""
            print(f"{tag} {label}{s.content[:300]}")


class Agent:
    """A named agent with its own system prompt, tools and (optional) memory.

    verbose=True prints each step live, which is great for teaching.
    """

    def __init__(self, llm: LLM, name: str = "agent", system: str = "You are a helpful assistant.",
                 tools: list[Tool] | None = None, max_iterations: int = 8, verbose: bool = False):
        self.llm, self.name, self.system = llm, name, system
        self.registry = ToolRegistry(tools)
        self.max_iterations = max_iterations
        self.verbose = verbose
        self.history: list[Message] = []  # persistent memory across run() calls if remember=True

    def add_tools(self, tools: list[Tool]) -> None:
        for t in tools:
            self.registry.add(t)

    def _log(self, step: Step, steps: list[Step]) -> None:
        steps.append(step)
        if self.verbose:
            print(f"[{self.name}] {step.kind}" + (f" {step.name}" if step.name else "") + f": {step.content[:200]}")

    def run(self, task: str, remember: bool = False) -> AgentResult:
        messages = [Message("system", self.system)] + (self.history if remember else []) + [Message("user", task)]
        steps: list[Step] = []
        specs = self.registry.specs() or None

        for i in range(1, self.max_iterations + 1):
            resp = self.llm.chat(messages, tools=specs)
            messages.append(resp.message)

            if not resp.tool_calls:  # model is done
                self._log(Step("final", resp.text), steps)
                if remember:
                    self.history = messages[1:]
                return AgentResult(resp.text, steps, messages, i)

            for tc in resp.tool_calls:
                self._log(Step("tool_call", str(tc.arguments), tc.name), steps)
                t = self.registry.get(tc.name)
                if t is None:
                    out = f"ERROR: unknown tool '{tc.name}'. Available: {self.registry.names()}"
                else:
                    try:
                        out = t.run(**tc.arguments)
                    except Exception as e:  # feed errors back so the model can self-correct
                        out = f"ERROR: {type(e).__name__}: {e}"
                self._log(Step("tool_result", out, tc.name), steps)
                messages.append(Message("tool", out, tool_call_id=tc.id, name=tc.name))

        msg = "Stopped: reached max_iterations without a final answer."
        return AgentResult(msg, steps, messages, self.max_iterations, stopped_by_limit=True)
