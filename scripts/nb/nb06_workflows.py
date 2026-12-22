from nb.common import M, C

NAME = "06_llm_workflows"
TITLE = "Step 6 - Calling LLMs: workflows (code decides the path)"
GOALS = ["Place a single call, a workflow, an agent and a multi-agent system on the autonomy spectrum",
         "Implement prompt chaining, routing, parallelization and evaluator-optimizer on support tasks"]

CELLS = [
    (M, """## Four ways to use an LLM
| | Who decides the steps? | Example in our shop | Cost / risk |
|---|---|---|---|
| **1. Single call** | nobody, one shot | "classify this e-mail" | lowest |
| **2. Workflow** | **your code** (fixed paths) | classify, then route, then answer | low, predictable |
| **3. Agent** | **the LLM** (loop with tools) | "sort out my late order" | medium |
| **4. Multi-agent** | several LLMs + a coordination rule | triage + billing + logistics | highest |

Rule of thumb: **use the simplest one that works**. This notebook is level 2. Workflows are predictable, testable and cheap."""),
    (M, "## 1. Prompt chaining\nFixed sequence; each output feeds the next; a *gate* can stop early. Task: turn an angry e-mail into a calm reply."),
    (C, '''from agentic.patterns import prompt_chain
email = "THIRD time I write!! Order 1002 still not here, your service is a joke. I want answers today."
outs = prompt_chain(llm, [
    "Extract the customer's problem and the order number in 2 short bullet points:\\n{input}",
    "Draft a short, empathetic reply (max 60 words) that addresses these points. Do not promise anything specific:\\n{input}",
    "Check the draft is polite and makes no promise. Return the final reply only:\\n{input}"],
    email, gate=lambda s: len(s) > 10)
for o in outs: print("-", o, "\\n")'''),
    (M, "## 2. Routing\nOne cheap classification, then a specialised path. This is the backbone of most support bots."),
    (C, '''from agentic.patterns import route
handlers = {
  "shipping": lambda q: llm.ask(f"You are the shipping specialist. Reply briefly to: {q}"),
  "returns":  lambda q: llm.ask(f"You are the returns specialist. Reply briefly to: {q}"),
  "billing":  lambda q: llm.ask(f"You are the billing specialist. Reply briefly to: {q}"),
  "other":    lambda q: "I'll pass you to a human colleague."}
for q in ["Where is my parcel?", "I was charged twice", "I want to send back my watch", "Can you sponsor my YouTube channel?"]:
    print(f"{route(llm, q, handlers, default='other')[0]:9} <- {q}")'''),
    (M, "## 3. Parallelization\nIndependent analyses at the same time: faster, and each prompt stays focused."),
    (C, '''from agentic.patterns import parallel
import time
t = time.time()
msg = "My smart watch battery dies in 3 hours, I paid 249 EUR and nobody answers my mails!"
analyses = parallel(lambda a: llm.ask(f"In one line, give the customer's {a}:\\n{msg}"),
                    ["main intent", "sentiment", "urgency (low/medium/high)"])
print(f"{time.time()-t:.1f}s", analyses)'''),
    (M, "## 4. Evaluator-optimizer\nA second call reviews the draft against rules and asks for a rewrite. Great for tone or compliance checks."),
    (C, '''from agentic.patterns import evaluator_optimizer
task = ("Write a reply (max 50 words) to a customer whose parcel is 3 days late. "
        "Rules: apologise once, no refund promise, give one next step.")
out = evaluator_optimizer(llm, task, max_rounds=2)
print("rounds:", out["rounds"]); print(out["final"])'''),
    (M, """## What workflows cannot do
Every path was written by us. If the customer says *"my order is late, and if it's more than 5 days, refund me"*, no fixed path can look up the order, compare dates and act. The next step is to let the **model choose the actions**.

Also: orchestrator-workers and plan-and-execute exist (`agentic/patterns.py`); they sit between workflows and agents.

## Why this matters
Workflows are what most production "AI features" really are. They are cheap, testable and predictable. A good engineer reaches for a workflow first and only upgrades to an agent when a fixed path cannot work."""),

    (M, """---
# Exercises
⬜ = to do, ✅ = works. Nothing crashes while you are unfinished.

## Exercise 1 - Triage workflow with a call budget (guided)
Build `triage(message)` with **exactly one** LLM call for classification (JSON: `intent`, `urgent`), then code decides:
- `urgent` is true -> return `"ESCALATE"`
- `intent` is `shipping` / `returns` / `billing` -> answer with a specialist prompt (a 2nd call)
- anything else -> return `"HUMAN"` (no 2nd call)

Count calls with `CountingLLM`. A workflow's cost is **predictable**: you can say it before running."""),
    (C, '''from agentic.notebook import check, safe, score
from agentic.llm import CountingLLM
from agentic.patterns import extract_json

counter = {"calls": 0, "input": 0, "output": 0}
cl = CountingLLM(llm, counter)

def triage(message: str) -> str:
    # TODO 1: ONE call: cl.ask(...) asking for JSON {"intent": ..., "urgent": true/false}; parse with extract_json
    # TODO 2: if urgent -> "ESCALATE"; if intent in shipping/returns/billing -> specialist answer; else "HUMAN"
    return "HUMAN"

CASES = [("Where is my parcel? Order 1002.", "answer", 2),
         ("THIS IS A SCAM, I will call my lawyer today!!", "ESCALATE", 1),
         ("Can you sponsor my channel?", "HUMAN", 1)]
for msg, expected, calls in CASES:
    counter.update(calls=0, input=0, output=0)
    out = safe(triage, msg)
    kind = out if out in ("ESCALATE", "HUMAN") else "answer"
    print(f"{kind:9} calls={counter['calls']}  <- {msg}")
    check(f"'{msg[:28]}...' -> {expected}, <= {calls} LLM calls (real model)", kind == expected and counter["calls"] <= calls,
          "is the JSON prompt strict? is the 2nd call only made when needed?")'''),
    (M, """## Exercise 2 - Parallel vs sequential: measure it (guided)
Claim: `parallel` is faster. Prove it with a stopwatch on 4 independent analyses. Then answer: *when would parallelism NOT help?*"""),
    (C, '''import time
from agentic.patterns import parallel
aspects = ["main intent", "sentiment", "urgency (low/medium/high)", "product mentioned"]
msg = "My smart watch battery dies in 3 hours, I paid 249 EUR and nobody answers my mails!"
ask = lambda a: llm.ask(f"In 5 words, the customer's {a}:\\n{msg}")

t = time.time()
# TODO: sequential version: a list comprehension calling ask(a) for each aspect
seq = []
t_seq = time.time() - t

t = time.time()
# TODO: parallel version: use parallel(ask, aspects)
par = []
t_par = time.time() - t

print(f"sequential {t_seq:.1f}s   parallel {t_par:.1f}s")
check("both versions produced 4 answers", len(seq) == 4 and len(par) == 4)
check("parallel is faster (real model with network latency)", len(seq) == 4 and t_par < t_seq, "free tiers may rate-limit: run again")'''),
    (C, '''WHEN_NOT = "TODO: name one case where parallelization does not help (hint: dependencies between steps, or rate limits)"
check("answered", not WHEN_NOT.startswith("TODO"))'''),
    (M, """## Exercise 3 - Design a workflow for YOUR scenario (open)
Pick one: **(a)** refund request e-mails, **(b)** product-review moderation, **(c)** weekly support report for the manager.

Draw it in the cell below as a list of steps, mark each step `LLM` or `CODE`, and choose which of the 4 patterns (chain, route, parallel, evaluator) each step uses. Then implement the smallest working version."""),
    (C, '''DESIGN = [
    # ("step name", "LLM" or "CODE", "pattern"),
    # ("classify the e-mail", "LLM", "route"),
]
def my_workflow(text):
    # TODO: implement your design with the functions from agentic.patterns
    return "not implemented"

check("designed at least 3 steps", len(DESIGN) >= 3)
check("at least one CODE step (not everything needs an LLM)", any(s[1] == "CODE" for s in DESIGN))
check("workflow runs", safe(my_workflow, "Hello") not in (None, "not implemented"))
score()'''),
]
