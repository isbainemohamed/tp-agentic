from nb.common import M, C

NAME = "09_multi_agent"
TITLE = "Step 9 - Calling LLMs: multi-agent systems"
GOALS = ["Split the support bot into specialists", "Build a supervisor and a handoff (swarm) topology", "Measure what multi-agent costs"]

CELLS = [
    (M, """## Why split one agent into several?
One agent with 7 tools and a long prompt gets confused and is hard to test. Specialists have **short prompts, few tools, one job**, and can even use different (cheaper) models.

We split NovaShop support into: **logistics** (orders and tracking), **billing/returns** (refunds, with the sensitive tools), and **policy** (help-center answers)."""),
    (C, '''from agentic import Agent
from agentic.llm import CountingLLM
from agentic.shop import Shop, shop_tools, build_index
from agentic.rag import rag_tool
shop = Shop(); index, _ = build_index()
counter = {"calls": 0, "input": 0, "output": 0}
cllm = CountingLLM(llm, counter)          # shared counter: measures the whole system

logistics = Agent(cllm, name="logistics", tools=shop_tools(shop, ["lookup_order", "track_package", "cancel_order"]),
                  system="You handle order status, tracking and cancellations. Ask for order number and e-mail if missing. Be brief.")
returns = Agent(cllm, name="returns", tools=shop_tools(shop, ["check_return_eligibility", "create_refund", "escalate_to_human"]),
                system="You handle returns and refunds. Always check eligibility first. Never promise refunds above 100 EUR. Be brief.")
policy = Agent(cllm, name="policy", tools=[rag_tool(index, "search_help_center", "Search the help center.")],
               system="You answer policy questions using search_help_center only, citing the article. Say 'I don't know' otherwise.")'''),
    (M, "## 1. Supervisor\nA manager agent that calls the specialists **as tools** and writes the final reply."),
    (C, '''from agentic.multiagent import make_supervisor
supervisor = make_supervisor(cllm, [
    (logistics, "order status, tracking, cancellations (needs order id + email)"),
    (returns, "returns and refunds (needs order id + email)"),
    (policy, "general policy questions: shipping, payments, warranty, promotions")])
cllm.reset()
r = supervisor.run("I'm Sofia (sofia@example.com). Where is order 1006, and what is your warranty on smart watches?")
r.show(); print("\\nANSWER:", r.output); print("LLM calls:", counter["calls"])'''),
    (M, "## 2. Handoff (swarm)\nNo manager: a **triage** agent transfers the conversation to the right specialist, who then talks to the customer. Good for support desks."),
    (C, '''from agentic.multiagent import handoff_tool, run_swarm
triage = Agent(cllm, name="triage", tools=[handoff_tool(returns), handoff_tool(logistics)],
               system="You are triage. Never solve problems yourself: call transfer_to_returns or transfer_to_logistics.")
cllm.reset()
out = run_swarm(triage, [triage, returns, logistics], "I'm Amina (amina@example.com). I want to return my headphones, order 1001.")
print("trail:", out["trail"]); print(out["output"]); print("LLM calls:", counter["calls"])'''),
    (M, "## 3. Other topologies (see `agentic/multiagent.py`)\n- **Pipeline**: draft -> compliance check -> send (assembly line).\n- **Debate**: peers argue, a judge decides (rarely needed in support)."),
    (M, """## 4. The honest trade-off
| | Single agent | Multi-agent |
|---|---|---|
| LLM calls per request | few | many (each hop is a call) |
| Latency / cost | low | higher |
| Prompt size per agent | large | small |
| Testing | one big surface | each specialist alone |
| Failure modes | tool confusion | lost context between agents, loops |

**Go multi-agent when** one agent's prompt/tools grow too big, teams own different domains, or sensitive tools need isolation. Otherwise stay with one agent. The next notebook measures it.

## Why this matters
"Multi-agent" is the most over-used word in AI right now. The skill is knowing when it pays for itself. These exercises make you **count**.

---
# Exercises
⬜ = to do, ✅ = works. Nothing crashes while you are unfinished.

## Exercise 1 - Add a specialist and prove the routing (guided)
Create a 4th agent, `loyalty`, that answers questions about gold membership using `search_help_center`. Add it to a new supervisor. Then verify **which specialist was actually called** by reading the supervisor's steps, not its final text."""),
    (C, '''from agentic.notebook import check, safe, score
from agentic.multiagent import make_supervisor

loyalty = None   # TODO: Agent(cllm, name="loyalty", tools=[rag_tool(index, "search_help_center", "...")], system="...")

def called_specialists(result):
    return [s.name for s in result.steps if s.kind == "tool_call"]

if loyalty is not None:
    sup2 = make_supervisor(cllm, [(logistics, "order status and tracking"), (returns, "returns and refunds"),
                                  (policy, "general policies"), (loyalty, "gold membership perks and tiers")])
    cllm.reset()
    res = sup2.run("What perks do gold members get?")
    print(called_specialists(res), "| LLM calls:", counter["calls"])
check("loyalty agent created", loyalty is not None)
check("supervisor delegated to ask_loyalty (real model)", loyalty is not None and "ask_loyalty" in called_specialists(res),
      "the description you gave the supervisor is what it routes on")'''),
    (M, """## Exercise 2 - The cost table (guided, real numbers)
Run the **same 3 questions** through (a) one agent with all tools and (b) the supervisor. Fill the table with measured calls and tokens. This is your evidence for the final decision."""),
    (C, '''from agentic.shop import make_support_agent
QUESTIONS = ["Do gold members pay for return shipping?",
             "I'm Amina, amina@example.com. Where is order 1002?",
             "I'm Sofia, sofia@example.com. Where is order 1006, and what is the warranty on smart watches?"]

def measure(bot_factory):
    calls = tokens = 0
    for q in QUESTIONS:
        cllm.reset()
        bot_factory().run(q)
        calls += counter["calls"]; tokens += counter["input"] + counter["output"]
    return calls, tokens

single_calls, single_tokens = 0, 0   # TODO: measure(lambda: make_support_agent(cllm, Shop(), index))
multi_calls,  multi_tokens  = 0, 0   # TODO: measure(lambda: <your supervisor>)

print(f"{'':14}{'LLM calls':>10}{'tokens':>10}\\nsingle agent {single_calls:>10}{single_tokens:>10}\\nmulti-agent  {multi_calls:>10}{multi_tokens:>10}")
check("measured both", single_calls > 0 and multi_calls > 0)
check("multi-agent used more calls than single (real model)", multi_calls > single_calls, "each delegation is an extra call")'''),
    (M, """## Exercise 3 - Free model for the cheap specialist (design + code)
Give `policy` a **free** model (`groq`, `openrouter:...:free`, or local `ollama`) while the supervisor and `returns` keep the stronger one. Measure the quality on the policy question with both models. Is the free one good enough for that job?"""),
    (C, '''from agentic import get_llm
cheap = None   # TODO: get_llm("groq") or get_llm("openrouter:meta-llama/llama-3.3-70b-instruct:free") or get_llm("ollama:qwen2.5:7b")
if cheap is not None:
    policy_cheap = Agent(CountingLLM(cheap, counter), name="policy", tools=[rag_tool(index, "search_help_center", "Search help center")],
                         system="Answer from search_help_center only, citing the article.")
    print(policy_cheap.run("Do gold members pay for return shipping?").output)
check("a cheaper model is wired in", cheap is not None)
VERDICT = "TODO: is the cheap model good enough here? what did you compare (answer, citation, calls)?"
check("wrote a verdict", not VERDICT.startswith("TODO"))
score()'''),
]
