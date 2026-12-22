"""Workflow patterns from Anthropic's "Building effective agents", as tiny functions.

Workflows = predefined code paths orchestrating LLM calls (predictable).
Agents    = the LLM decides the path (flexible).  Start simple, add complexity only when needed.
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from .llm import LLM


def extract_json(text: str):
    """Pull the first JSON object/array out of an LLM reply (handles ```json fences)."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
    return json.loads(m.group(1) if m else text)


# 1. Prompt chaining -------------------------------------------------------
def prompt_chain(llm: LLM, steps: list[str], first_input: str, gate: Callable[[str], bool] | None = None) -> list[str]:
    """Each step is a template containing {input}. Optional `gate` can abort early."""
    outs, cur = [], first_input
    for tpl in steps:
        cur = llm.ask(tpl.format(input=cur))
        outs.append(cur)
        if gate and not gate(cur):
            outs.append("[gate failed - chain stopped]")
            break
    return outs


# 2. Routing ----------------------------------------------------------------
def route(llm: LLM, query: str, routes: dict[str, Callable[[str], str]], default: str | None = None) -> tuple[str, str]:
    """LLM classifies the query, then the matching handler runs. Returns (route, answer)."""
    labels = ", ".join(routes)
    pick = llm.ask(f"Classify the request into exactly one label from: {labels}.\n"
                   f"Reply with the label only.\n\nRequest: {query}").strip().lower()
    pick = next((r for r in routes if r.lower() in pick), default or next(iter(routes)))
    return pick, routes[pick](query)


# 3. Parallelization --------------------------------------------------------
def parallel(fn: Callable[[str], str], inputs: list[str], workers: int = 4) -> list[str]:
    """Sectioning: run the same job over independent inputs concurrently."""
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(fn, inputs))


def vote(llm: LLM, prompt: str, n: int = 3, temperature: float = 0.8) -> tuple[str, list[str]]:
    """Voting: sample n answers, return the majority (self-consistency)."""
    answers = parallel(lambda _: llm.ask(prompt, temperature=temperature).strip(), [""] * n, workers=n)
    return max(set(answers), key=answers.count), answers


# 4. Orchestrator-workers ---------------------------------------------------
def orchestrate(llm: LLM, task: str, worker: Callable[[str], str] | None = None) -> dict:
    """Orchestrator plans subtasks dynamically, workers do them, orchestrator synthesizes."""
    plan = extract_json(llm.ask(
        f'Break this task into 2-4 independent subtasks. Reply as a JSON list of strings only.\nTask: {task}'))
    worker = worker or (lambda s: llm.ask(s))
    results = parallel(worker, plan)
    joined = "\n\n".join(f"## {s}\n{r}" for s, r in zip(plan, results))
    final = llm.ask(f"Task: {task}\n\nSubtask results:\n{joined}\n\nSynthesize one coherent final answer.")
    return {"plan": plan, "results": results, "final": final}


# 5. Evaluator-optimizer ----------------------------------------------------
def evaluator_optimizer(llm: LLM, task: str, max_rounds: int = 3, critic: LLM | None = None) -> dict:
    """Generate -> critique -> refine until the evaluator says PASS. The critic can be a different model."""
    critic = critic or llm
    draft = llm.ask(task)
    history = [draft]
    for _ in range(max_rounds):
        verdict = critic.ask(f"Task: {task}\n\nDraft:\n{draft}\n\n"
                             "Evaluate strictly. Reply 'PASS' if excellent, otherwise 'FAIL: <specific feedback>'.")
        if verdict.strip().upper().startswith("PASS"):
            break
        draft = llm.ask(f"Task: {task}\n\nPrevious draft:\n{draft}\n\nFeedback:\n{verdict}\n\nWrite an improved version.")
        history.append(draft)
    return {"final": draft, "rounds": len(history), "history": history}


# 6. Plan-and-execute -------------------------------------------------------
def plan_and_execute(llm: LLM, task: str, executor: Callable[[str], str]) -> dict:
    """Plan once up front, execute step by step (each step sees previous results), then summarize."""
    plan = extract_json(llm.ask(f"Write a short numbered plan (max 5 steps) as a JSON list of strings.\nTask: {task}"))
    done: list[tuple[str, str]] = []
    for step in plan:
        ctx = "\n".join(f"- {s}: {r}" for s, r in done)
        done.append((step, executor(f"Overall task: {task}\nDone so far:\n{ctx or 'nothing'}\n\nNow do: {step}")))
    summary = llm.ask(f"Task: {task}\nResults:\n" + "\n".join(f"- {s}: {r}" for s, r in done) + "\n\nGive the final answer.")
    return {"plan": plan, "done": done, "final": summary}
