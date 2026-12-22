"""Multi-agent topologies built on `Agent`.

* Supervisor : a manager agent that delegates to specialists exposed as *tools*
* Handoff    : an agent transfers control to another (swarm-style)
* Debate     : peers argue in rounds, a judge decides
* Pipeline   : fixed sequence of specialists (assembly line)
"""
from __future__ import annotations

from .agent import Agent, AgentResult
from .llm import LLM
from .tools import Tool, tool


# ---------------------------------------------------------------- supervisor
def agent_as_tool(agent: Agent, description: str | None = None) -> Tool:
    """Wrap an agent so another agent can call it like any function."""

    @tool(name=f"ask_{agent.name}", description=description or f"Delegate a task to the {agent.name} specialist.")
    def _delegate(task: str) -> str:
        """Args:
            task: a complete, self-contained instruction for the specialist.
        """
        return agent.run(task).output

    return _delegate


def make_supervisor(llm: LLM, specialists: list[tuple[Agent, str]], verbose: bool = False) -> Agent:
    """specialists = [(agent, 'when to use it'), ...]"""
    team = "\n".join(f"- ask_{a.name}: {d}" for a, d in specialists)
    return Agent(
        llm, name="supervisor", verbose=verbose,
        system=("You are a supervisor. Decompose the user's request, delegate each part to the right "
                f"specialist via tools, then combine the results.\nSpecialists:\n{team}\n"
                "Never do specialist work yourself."),
        tools=[agent_as_tool(a, d) for a, d in specialists],
    )


# ---------------------------------------------------------------- handoff
HANDOFF_PREFIX = "__handoff__:"


def handoff_tool(target: Agent) -> Tool:
    @tool(name=f"transfer_to_{target.name}", description=f"Transfer the conversation to {target.name}.")
    def _t(reason: str = "") -> str:
        """Args:
            reason: why the transfer is needed.
        """
        return HANDOFF_PREFIX + target.name

    return _t


def run_swarm(start: Agent, agents: list[Agent], task: str, max_handoffs: int = 5) -> dict:
    """Run `start`; if it calls transfer_to_X, continue with X on the same task + context."""
    by_name = {a.name: a for a in agents}
    current, trail, context = start, [start.name], task
    for _ in range(max_handoffs + 1):
        res: AgentResult = current.run(context)
        target = next((s.content.removeprefix(HANDOFF_PREFIX) for s in res.steps
                       if s.kind == "tool_result" and s.content.startswith(HANDOFF_PREFIX)), None)
        if not target or target not in by_name:
            return {"output": res.output, "trail": trail}
        context = f"{task}\n\n(Transferred from {current.name}. Prior notes: {res.output})"
        current = by_name[target]
        trail.append(current.name)
    return {"output": "Too many handoffs.", "trail": trail}


# ---------------------------------------------------------------- debate
def debate(debaters: list[LLM], judge: LLM, question: str, rounds: int = 2) -> dict:
    """Each debater answers, sees the others' answers, may revise; judge picks the final answer."""
    answers = [d.ask(f"Question: {question}\nGive your best answer with brief reasoning.") for d in debaters]
    transcript = [list(answers)]
    for _ in range(rounds - 1):
        new = []
        for i, d in enumerate(debaters):
            others = "\n".join(f"Peer {j}: {a}" for j, a in enumerate(answers) if j != i)
            new.append(d.ask(f"Question: {question}\nYour answer: {answers[i]}\n{others}\n"
                             "Critically reconsider. Give your final answer."))
        answers = new
        transcript.append(list(answers))
    ans = "\n".join(f"Candidate {i}: {a}" for i, a in enumerate(answers))
    final = judge.ask(f"Question: {question}\n{ans}\nAs judge, give the single best final answer.")
    return {"final": final, "transcript": transcript}


# ---------------------------------------------------------------- pipeline
def pipeline(stages: list[Agent], task: str) -> list[tuple[str, str]]:
    """Output of stage i becomes input of stage i+1."""
    out, cur = [], task
    for a in stages:
        cur = a.run(cur).output
        out.append((a.name, cur))
    return out
