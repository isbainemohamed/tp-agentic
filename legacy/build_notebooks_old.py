"""Generates notebooks/*.ipynb. Run: python scripts/build_notebooks.py"""
from pathlib import Path

import nbformat as nbf

OUT = Path(__file__).resolve().parent.parent / "notebooks"
OUT.mkdir(exist_ok=True)

SETUP = '''import sys, os
if "google.colab" in sys.modules and not os.path.exists("../agentic"):   # Google Colab: run 00_colab_start first
    os.chdir("/content/tp-agentic-ai/notebooks")
sys.path.insert(0, "..")                       # make the `agentic` package importable
from agentic.notebook import setup, KB, MCP_SERVER
llm = setup()                                  # reads .env; set LLM_MODEL=mock to run without any key'''


def nb(name, title, goals, cells):
    n = nbf.v4.new_notebook()
    head = f"# {title}\n\n**Objectifs / Goals**\n" + "\n".join(f"- {g}" for g in goals)
    n.cells = [nbf.v4.new_markdown_cell(head), nbf.v4.new_code_cell(SETUP)]
    for kind, src in cells:
        n.cells.append((nbf.v4.new_markdown_cell if kind == "md" else nbf.v4.new_code_cell)(src.strip("\n")))
    n.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nbf.write(n, OUT / f"{name}.ipynb")


M, C = "md", "code"

# ---------------------------------------------------------------------------------------------
COLAB_BADGE = "[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/YOUR_USER/tp-agentic-ai/blob/main/notebooks/00_colab_start.ipynb)"
c = nbf.v4.new_notebook()
c.cells = [
    nbf.v4.new_markdown_cell(f"# TP0 - Google Colab setup (skip this if you run locally)\n\n{COLAB_BADGE}\n\n"
        "Run the cells below **once per Colab session**, then open any other notebook from the file browser (left panel, `tp-agentic-ai/notebooks/`).\n\n"
        "## 1. Add your API key (optional)\nClick the **key icon** in the left sidebar -> *Add new secret*, turn on *Notebook access*. Names: "
        "`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` or `GROQ_API_KEY`, and optionally `LLM_MODEL` (e.g. `gemini:gemini-2.5-flash`). "
        "No key? Use `LLM_MODEL=mock`. Gemini and Groq have free tiers. Ollama needs a local machine and does not work on Colab."),
    nbf.v4.new_markdown_cell("## 2. Get the project\nChoose **A** (GitHub URL set by your instructor) or **B** (upload the `tp-agentic-ai.zip` they gave you)."),
    nbf.v4.new_code_cell('''# --- Option A: clone from GitHub ---
REPO_URL = ""     # e.g. "https://github.com/YOUR_USER/tp-agentic-ai.git"
if REPO_URL:
    !rm -rf /content/tp-agentic-ai && git clone --depth 1 {REPO_URL} /content/tp-agentic-ai'''),
    nbf.v4.new_code_cell('''# --- Option B: upload a zip (run this cell only if REPO_URL is empty) ---
import os
if not os.path.exists("/content/tp-agentic-ai"):
    from google.colab import files
    up = files.upload()                       # pick tp-agentic-ai.zip
    name = next(iter(up))
    !unzip -q -o "{name}" -d /content
    if not os.path.exists("/content/tp-agentic-ai"):
        print("Zip must contain a top-level folder named tp-agentic-ai/")'''),
    nbf.v4.new_markdown_cell("## 3. Install dependencies"),
    nbf.v4.new_code_cell('!pip install -q "openai>=1.50" "anthropic>=0.40" "mcp>=1.2,<2" python-dotenv'),
    nbf.v4.new_markdown_cell("## 4. Check everything works"),
    nbf.v4.new_code_cell('''import sys, os
os.chdir("/content/tp-agentic-ai/notebooks"); sys.path.insert(0, "..")
from agentic.notebook import setup
llm = setup()
print(llm.ask("Say hello in 5 words."))'''),
    nbf.v4.new_markdown_cell("If you see a reply, open `01_llm_providers.ipynb`. If you get *Missing ..._API_KEY*, check the secret name and that *Notebook access* is on. "
        "Files in `/content` vanish when the session ends; save your edited notebooks to Drive (File -> Save a copy in Drive)."),
]
c.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
nbf.write(c, OUT / "00_colab_start.ipynb")

# ---------------------------------------------------------------------------------------------
nb("01_llm_providers", "TP1 - Talking to LLMs: one interface, many providers",
   ["Call OpenAI, Claude, Gemini and open-source models through ONE interface",
    "Understand why most providers share the OpenAI-compatible API (and how Claude differs)",
    "Compare models on the same prompt"],
   [(M, "## 1. Switching provider = changing a string\n`get_llm('provider:model')` returns an object with the same `.chat()` / `.ask()` methods."),
    (C, "print(llm.ask('In one sentence: what is an AI agent?'))"),
    (M, "## 2. The provider registry\nEvery name below (except `anthropic`) is reached with the *same* client and a different `base_url`."),
    (C, "from agentic.llm import OPENAI_COMPATIBLE\nfor k, (url, env, model) in OPENAI_COMPATIBLE.items():\n    print(f'{k:11} {env:20} default={model:40} {url or \"api.openai.com\"}')"),
    (M, "## 3. Under the hood: the two wire formats\nSame conversation, two JSON shapes. This is exactly what the adapters in `agentic/llm.py` translate."),
    (C, '''import json
from agentic.llm import Message, ToolCall, OpenAICompatLLM, AnthropicLLM
convo = [Message("system", "Be brief."), Message("user", "Weather in Paris?"),
         Message("assistant", "", [ToolCall("t1", "get_weather", {"city": "Paris"})]),
         Message("tool", "18C sunny", tool_call_id="t1")]
print("OPENAI-style:"); print(json.dumps(OpenAICompatLLM.to_wire(convo), indent=1))
system, wire = AnthropicLLM.to_wire(convo)
print("\\nANTHROPIC-style (system is separate, tool results are user content blocks):")
print("system =", system); print(json.dumps(wire, indent=1))'''),
    (M, "## 4. Compare several models\nAdd the specs you have keys for (or a local Ollama model). Unavailable ones are skipped."),
    (C, '''from agentic.llm import get_llm
import time
candidates = ["openai:gpt-4o-mini", "anthropic:claude-sonnet-5-5", "gemini:gemini-2.5-flash",
              "ollama:llama3.1", "groq:llama-3.3-70b-versatile"]
prompt = "Explain RAG in exactly 15 words."
for spec in candidates:
    try:
        m = get_llm(spec); t = time.time(); out = m.ask(prompt)
        print(f"{spec:36} {time.time()-t:4.1f}s  {out}")
    except Exception as e:
        print(f"{spec:36} skipped ({type(e).__name__})")'''),
    (M, "## Exercise\n1. Add a new provider (e.g. `deepseek`, base URL `https://api.deepseek.com/v1`) to `OPENAI_COMPATIBLE` - how many lines did it take?\n2. Why does `temperature=0` not guarantee identical outputs across providers?"),
    ])

# ---------------------------------------------------------------------------------------------
nb("02_tools_and_agent_loop", "TP2 - Tools and the agent loop (from scratch)",
   ["See tool calling as raw JSON", "Build a ReAct-style loop by hand", "Use the `Agent` class, error recovery, memory and iteration limits"],
   [(M, "## 1. A tool is a function + a JSON schema\nThe `@tool` decorator builds the schema from type hints and the docstring."),
    (C, '''from agentic import tool
import json

@tool
def convert_currency(amount: float, rate: float) -> str:
    """Convert an amount using an exchange rate.

    Args:
        amount: amount in the source currency.
        rate: target units per 1 source unit.
    """
    return f"{amount * rate:.2f}"

print(json.dumps(convert_currency.spec, indent=1))'''),
    (M, "## 2. One raw tool-calling round trip\nThe model does **not** run the function. It only *asks* us to."),
    (C, '''from agentic import Message
msgs = [Message("user", "How much is 250 EUR in USD at rate 1.08? Use the tool.")]
r = llm.chat(msgs, tools=[convert_currency.spec])
print("text      :", r.text)
print("tool calls:", r.tool_calls)'''),
    (M, "## 3. The loop by hand (this is ALL an agent is)"),
    (C, '''def my_agent(task, tools, max_iter=5):
    registry = {t.name: t for t in tools}
    msgs = [Message("system", "Use tools when useful."), Message("user", task)]
    for i in range(max_iter):
        r = llm.chat(msgs, tools=[t.spec for t in tools])
        msgs.append(r.message)
        if not r.tool_calls:
            return r.text
        for tc in r.tool_calls:                                   # act
            result = registry[tc.name].run(**tc.arguments)
            print(f"  step {i}: {tc.name}({tc.arguments}) -> {result}")
            msgs.append(Message("tool", result, tool_call_id=tc.id, name=tc.name))   # observe
    return "max iterations"

print(my_agent("How much is 250 EUR in USD at rate 1.08?", [convert_currency]))'''),
    (M, "## 4. The framework `Agent` (same loop + error handling + trace)"),
    (C, '''from agentic import Agent, calculator, get_time
agent = Agent(llm, name="helper", tools=[calculator, get_time, convert_currency], verbose=False,
              system="You are a precise assistant. Always use tools for math and time.")
res = agent.run("What is 17% of 2350, then convert that to USD at rate 1.08?")
res.show(); print("\\nANSWER:", res.output)'''),
    (M, "## 5. Safety rails: errors and iteration limits"),
    (C, '''from agentic import MockLLM, mock_tool_call
# A scripted model that keeps calling a missing tool -> the loop recovers, then stops at the limit
stuck = Agent(MockLLM(lambda m, t: mock_tool_call("does_not_exist")), max_iterations=3)
r = stuck.run("anything"); r.show(); print("stopped_by_limit =", r.stopped_by_limit)'''),
    (M, "## 6. Memory\nWith `remember=True` the history persists between calls (short-term memory = the context window)."),
    (C, '''a = Agent(llm, name="mem")
a.run("My favourite language is OCaml.", remember=True)
print(a.run("What is my favourite language?", remember=True).output)'''),
    (M, "## Exercise\nWrite a `@tool` called `word_count(text)` and a `read_file(path)` tool. Which one is dangerous to give an agent without restrictions, and why?"),
    ])

# ---------------------------------------------------------------------------------------------
nb("03_rag_from_scratch", "TP3 - RAG from scratch",
   ["Load, chunk, index and retrieve documents", "Compare BM25, vector and hybrid retrieval with a metric", "Generate grounded answers with citations"],
   [(M, "## 1. Load and chunk\nWe use the course knowledge base in `data/knowledge_base/`."),
    (C, '''from agentic.rag import load_documents, build_chunks
docs = load_documents(KB)
print([name for name, _ in docs])
chunks = build_chunks(docs, size=400, overlap=60)
print(len(chunks), "chunks;  example:\\n", chunks[3])'''),
    (M, "### Experiment: chunk size\nTry `size=150`, `400`, `2000`. What happens to the number of chunks and to retrieval quality (section 3)?"),
    (M, "## 2. Build three retrievers"),
    (C, '''from agentic.rag import BM25Index, VectorIndex, HybridIndex
bm25 = BM25Index(chunks)
vec  = VectorIndex(chunks)                 # offline hashing embedder: fast, NOT semantic
hyb  = HybridIndex([bm25, vec])            # Reciprocal Rank Fusion
for name, idx in [("bm25", bm25), ("vector", vec), ("hybrid", hyb)]:
    print(f"--- {name}")
    for c, s in idx.search("What does RRF do?", k=3):
        print(f"  {s:.3f} {c.id}: {c.text[:70]!r}")'''),
    (M, "### Optional: real embeddings (semantic search)\nAny OpenAI-compatible provider works; Ollama is free and local (`ollama pull nomic-embed-text`)."),
    (C, '''# from agentic.rag import APIEmbedder
# sem = VectorIndex(chunks, APIEmbedder("ollama", "nomic-embed-text"))   # or ("openai","text-embedding-3-small"), ("gemini","text-embedding-004")
# print(sem.search("how do agents avoid endless loops?", k=2))'''),
    (M, "## 3. Evaluate retrieval (hit rate @ k)\nNever tune RAG by feeling. Build a small question -> expected-document set."),
    (C, '''from agentic.rag import hit_rate
QA = [("What is Reciprocal Rank Fusion?", "rag.md"),
      ("What transports does MCP use?", "mcp.md"),
      ("What is the supervisor pattern?", "multi_agent.md"),
      ("How does Anthropic handle the system prompt?", "providers.md"),
      ("What protects an agent against infinite loops?", "agents.md")]
for name, idx in [("bm25", bm25), ("vector", vec), ("hybrid", hyb)]:
    print(f"{name:7} hit@1={hit_rate(idx, QA, 1):.2f}  hit@3={hit_rate(idx, QA, 3):.2f}")'''),
    (M, "## 4. Generate a grounded answer"),
    (C, '''from agentic.rag import rag_answer
out = rag_answer(llm, hyb, "How does hybrid search work and what is RRF?")
print(out["answer"]); print("\\nSOURCES:", out["sources"])'''),
    (M, "## 5. Hallucination test\nAsk something NOT in the documents. A good RAG prompt makes the model refuse."),
    (C, 'print(rag_answer(llm, hyb, "Who won the 2018 football World Cup?")["answer"])'),
    (M, "## Exercise\n1. Add your own `.md` file to the knowledge base and 3 new QA pairs. Does hit@3 still hold?\n2. Implement a `rerank` step: ask the LLM to score each retrieved chunk 0-10 and keep the top 2."),
    ])

# ---------------------------------------------------------------------------------------------
nb("04_agentic_rag", "TP4 - Agentic RAG: the agent decides when to retrieve",
   ["Expose retrieval as a tool", "Multi-hop questions that need several searches", "Combine RAG with other tools"],
   [(M, "Classic RAG always retrieves once. **Agentic RAG** lets the agent rewrite queries, search several times, or skip search."),
    (C, '''from agentic import Agent, calculator
from agentic.rag import load_documents, build_chunks, BM25Index, VectorIndex, HybridIndex, rag_tool
chunks = build_chunks(load_documents(KB), size=400, overlap=60)
index = HybridIndex([BM25Index(chunks), VectorIndex(chunks)])
search = rag_tool(index, "search_course", "Search the AI course notes (agents, RAG, MCP, multi-agent, providers).")
agent = Agent(llm, name="tutor", tools=[search, calculator], max_iterations=6,
              system="You are a course tutor. Search the notes before answering course questions, "
                     "search again with a different query if needed, and cite sources like [file#n].")'''),
    (M, "## Multi-hop question\nNeeds facts from two different documents."),
    (C, '''r = agent.run("Which pattern uses specialists exposed as tools, and which protocol could I use to publish those tools to any client?")
r.show(); print("\\nANSWER:", r.output)'''),
    (M, "## Question that needs NO retrieval"),
    (C, 'agent.run("What is 15 * 12?").show()'),
    (M, "## Compare: naive RAG vs agentic RAG\nCount the searches the agent performed."),
    (C, '''r = agent.run("Compare BM25 and dense retrieval, and tell me what an MCP server exposes.")
print("searches performed:", sum(s.kind == "tool_call" and s.name == "search_course" for s in r.steps))
print(r.output)'''),
    (M, "## Exercise\nAdd a `grade_documents` step: after each search, the agent must judge relevance and re-query when poor (Corrective RAG). Hint: put the rule in the system prompt first, then try enforcing it in code."),
    ])

# ---------------------------------------------------------------------------------------------
nb("05_mcp", "TP5 - Model Context Protocol (MCP)",
   ["Understand host / client / server and JSON-RPC", "Connect to a real MCP server over stdio", "Use MCP tools from any LLM provider", "Write your own MCP tool"],
   [(M, "## 1. What does MCP actually say on the wire?\nNo SDK: we start the server as a subprocess and speak JSON-RPC 2.0 by hand."),
    (C, '''import sys, json
from agentic.mcp_bridge import raw_jsonrpc_handshake
init, tools = raw_jsonrpc_handshake(sys.executable, [str(MCP_SERVER)])
print("server:", init["result"]["serverInfo"])
print("tools :", [t["name"] for t in tools["result"]["tools"]])
print(json.dumps(tools["result"]["tools"][0], indent=1))'''),
    (M, "## 2. The same thing with the official SDK\nOur `MCPConnection` wraps the async SDK so it works in a notebook."),
    (C, '''from agentic.mcp_bridge import MCPConnection
conn = MCPConnection(sys.executable, [str(MCP_SERVER)])
print("TOOLS    :", [t.name for t in conn.list_tools()])
print("RESOURCES:", [str(r.uri) for r in conn.list_resources()])
print("PROMPTS  :", [p.name for p in conn.list_prompts()])'''),
    (M, "## 3. Call primitives directly"),
    (C, '''print(conn.call("student_grades", {"name": "Amina"}))
print(conn.call("course_average", {"course": "Machine Learning"}))
print(conn.read_resource("kb://index"))
print(conn.get_prompt("explain_concept", {"concept": "MCP", "level": "beginner"}))
print(conn.call("read_note", {"filename": "../students.sql"}))   # path traversal is blocked'''),
    (M, "## 4. Give MCP tools to an agent\nBecause MCP tools become our standard `Tool`, they work with **every** provider (OpenAI, Claude, Gemini, Ollama...)."),
    (C, '''from agentic import Agent
agent = Agent(llm, name="analyst", tools=conn.as_tools(), max_iterations=6,
              system="You are a data analyst. Use the tools to answer; never guess numbers.")
r = agent.run("Who has the best Agentic AI grade, and what is the class average for that course?")
r.show(); print("\\nANSWER:", r.output)'''),
    (M, "## 5. Mix MCP tools with local tools and RAG"),
    (C, '''from agentic import calculator
from agentic.rag import load_documents, build_chunks, BM25Index, rag_tool
kb = rag_tool(BM25Index(build_chunks(load_documents(KB))))
big = Agent(llm, tools=conn.as_tools() + [kb, calculator])
print(len(big.registry), "tools:", big.registry.names())'''),
    (M, "## 6. Security discussion\n- Which tool above is the riskiest? Why does `read_note` resolve paths before checking?\n- What is *prompt injection through tool results* and how would a malicious document in `data/` exploit an agent?\n- Which tools should require human confirmation?"),
    (C, "conn.close()"),
    (M, "## Exercise\nOpen `mcp_servers/course_server.py` and add a tool `top_students(n: int)`. Re-run sections 2-4 - the agent should find it **without changing any client code**. That is the point of MCP.\n\nTry it with an external inspector: `npx @modelcontextprotocol/inspector python mcp_servers/course_server.py`."),
    ])

# ---------------------------------------------------------------------------------------------
nb("06_agentic_patterns", "TP6 - Agentic workflow patterns",
   ["Implement the 6 core patterns", "Know when a workflow beats an agent", "Mix providers: one model generates, another judges"],
   [(M, "> Workflows = *code* decides the path. Agents = *LLM* decides. Start with the simplest that works."),
    (M, "## 1. Prompt chaining\nFixed sequence; each output feeds the next; a *gate* can stop early."),
    (C, '''from agentic.patterns import prompt_chain
outs = prompt_chain(llm, [
    "Write a 3-bullet outline for a blog post about: {input}",
    "Write a 80-word intro paragraph from this outline:\\n{input}",
    "Translate this to French:\\n{input}"], "why students should learn agentic AI",
    gate=lambda s: len(s) > 20)
for o in outs: print("-", o[:200], "\\n")'''),
    (M, "## 2. Routing"),
    (C, '''from agentic.patterns import route
handlers = {"math": lambda q: llm.ask(f"Solve step by step: {q}"),
            "code": lambda q: llm.ask(f"Answer as a senior engineer: {q}"),
            "chitchat": lambda q: llm.ask(f"Reply casually: {q}")}
for q in ["What is 37*91?", "How do I reverse a list in Python?", "How's it going?"]:
    print(route(llm, q, handlers)[0], "<-", q)'''),
    (M, "## 3. Parallelization: sectioning and voting"),
    (C, '''from agentic.patterns import parallel, vote
import time
t = time.time()
reviews = parallel(lambda aspect: llm.ask(f"Review this function ONLY for {aspect} in 1 sentence: def f(x): return eval(x)"),
                   ["security", "performance", "readability"])
print(f"{time.time()-t:.1f}s", reviews)
best, all_answers = vote(llm, "Is 221 prime? Answer only yes or no.", n=3)
print("vote:", best, all_answers)'''),
    (M, "## 4. Orchestrator-workers\nThe subtasks are **not known in advance**; the orchestrator invents them."),
    (C, '''from agentic.patterns import orchestrate
out = orchestrate(llm, "Prepare a one-page briefing on RAG vs fine-tuning for a CTO")
print("PLAN:", out["plan"]); print("\\nFINAL:", out["final"])'''),
    (M, "## 5. Evaluator-optimizer\nThe critic can be a **different model** (cross-provider review). Set `CRITIC` to another spec if you have a second key."),
    (C, '''from agentic.patterns import evaluator_optimizer
from agentic.llm import get_llm
CRITIC = None            # e.g. "anthropic:claude-sonnet-5-5" while the writer is openai/gemini/ollama
critic = get_llm(CRITIC) if CRITIC else llm
out = evaluator_optimizer(llm, "Write a tagline for an AI tutoring app, max 8 words.", max_rounds=3, critic=critic)
print("rounds:", out["rounds"]); [print("-", h) for h in out["history"]]'''),
    (M, "## 6. Plan-and-execute\nPlans once, executes with an agent that has tools."),
    (C, '''from agentic import Agent, calculator
from agentic.patterns import plan_and_execute
worker = Agent(llm, tools=[calculator], system="Execute the step. Use the calculator for math.")
out = plan_and_execute(llm, "Compute the monthly cost of 3 servers at 0.12 EUR/hour for 730 hours, with 20% tax",
                       lambda s: worker.run(s).output)
print(out["plan"]); print(out["final"])'''),
    (M, "## Decision table\n| Need | Pattern |\n|---|---|\n| Fixed steps, verifiable | Prompt chaining |\n| Different input types | Routing |\n| Speed / confidence | Parallelization |\n| Unknown subtasks | Orchestrator-workers |\n| Quality bar | Evaluator-optimizer |\n| Long multi-step goal | Plan-and-execute |\n\n## Exercise\nAdd a *reflection* loop to `plan_and_execute`: if a step's result looks wrong, re-plan the remaining steps."),
    ])

# ---------------------------------------------------------------------------------------------
nb("07_multi_agent", "TP7 - Multi-agent systems",
   ["Build specialist agents", "Supervisor, handoff, debate and pipeline topologies", "Use a different provider per agent"],
   [(M, "## 1. Specialists\nEach has a narrow prompt and its own tools. Tip: use a small/cheap model for simple roles, a stronger one for the supervisor."),
    (C, '''from agentic import Agent, calculator
from agentic.rag import load_documents, build_chunks, BM25Index, rag_tool
from agentic.mcp_bridge import MCPConnection
import sys
conn = MCPConnection(sys.executable, [str(MCP_SERVER)])
kb = rag_tool(BM25Index(build_chunks(load_documents(KB))))

researcher = Agent(llm, name="researcher", tools=[kb], system="You research course concepts using search_docs. Be factual, cite sources.")
analyst    = Agent(llm, name="analyst", tools=conn.as_tools() + [calculator], system="You analyse student data via tools. Never invent numbers.")
writer     = Agent(llm, name="writer", system="You turn notes into a clear, short report with headings.")'''),
    (M, "## 2. Supervisor pattern\nSpecialists are exposed to the supervisor **as tools**."),
    (C, '''from agentic.multiagent import make_supervisor
sup = make_supervisor(llm, [(researcher, "course concepts and definitions"),
                            (analyst, "student grades and statistics"),
                            (writer, "formatting the final report")])
sup_run = sup.run("Write a short report: what is agentic RAG, and how did students do in the Agentic AI course?")
sup_run.show(); print("\\nREPORT:\\n", sup_run.output)'''),
    (M, "## 3. Handoff (swarm)\nNo manager: agents pass the baton. Useful for support desks."),
    (C, '''from agentic.multiagent import handoff_tool, run_swarm
tech = Agent(llm, name="tech", system="You are tech support. Solve the technical problem.")
billing = Agent(llm, name="billing", system="You are billing support. Resolve invoice issues.")
triage = Agent(llm, name="triage", tools=[handoff_tool(tech), handoff_tool(billing)],
               system="You are triage. Never solve problems yourself: call transfer_to_tech or transfer_to_billing.")
out = run_swarm(triage, [triage, tech, billing], "I was charged twice for my subscription.")
print("trail:", out["trail"]); print(out["output"])'''),
    (M, "## 4. Debate\nIdeal for reasoning questions. **Different providers disagree in useful ways** - list as many specs as you have access to."),
    (C, '''from agentic.llm import get_llm
from agentic.multiagent import debate
specs = [None, None, None]       # e.g. ["openai:gpt-4o-mini", "anthropic:claude-sonnet-5-5", "gemini:gemini-2.5-flash"]
debaters = [get_llm(s) if s else llm for s in specs]
out = debate(debaters, judge=llm, question="Is it better to fine-tune a model or use RAG for a company FAQ bot?", rounds=2)
for i, rnd in enumerate(out["transcript"]): print(f"round {i}:", [a[:100] for a in rnd])
print("\\nJUDGE:", out["final"])'''),
    (M, "## 5. Pipeline"),
    (C, '''from agentic.multiagent import pipeline
for name, text in pipeline([researcher, writer], "Explain MCP to a first-year student in 5 lines"):
    print(f"[{name}]", text[:300], "\\n")'''),
    (M, "## 6. Cost and latency reality check\nEvery delegation is at least one extra LLM call. Count calls for the supervisor run above:"),
    (C, '''msgs = sup_run.messages
print("supervisor LLM turns:", sum(m.role == "assistant" for m in msgs),
      "| delegations:", sum(s.kind == "tool_call" for s in sup_run.steps))
conn.close()'''),
    (M, "## Exercise\nGive each agent a **different provider** (e.g. supervisor = Claude, researcher = a local Llama via Ollama, writer = Gemini). The `Agent` takes any `LLM`, so this is a one-line change per agent. What breaks first with small local models?"),
    ])

# ---------------------------------------------------------------------------------------------
nb("08_capstone", "TP8 - Capstone: Course assistant",
   ["Combine RAG + MCP + multi-agent + a quality loop", "Evaluate the final system", "Reflect on cost, safety and observability"],
   [(M, '''## Brief
Build a **Course Assistant** that can:
1. answer concept questions from the notes (RAG),
2. answer data questions about students (MCP),
3. produce a polished report (writer + evaluator-optimizer),
4. route requests to the right path.

Architecture: `router -> {rag agent | data agent | report team}`. Complete the `TODO`s.'''),
    (C, '''import sys
from agentic import Agent, calculator
from agentic.rag import load_documents, build_chunks, BM25Index, VectorIndex, HybridIndex, rag_tool
from agentic.mcp_bridge import MCPConnection
from agentic.patterns import route, evaluator_optimizer
from agentic.multiagent import make_supervisor

conn = MCPConnection(sys.executable, [str(MCP_SERVER)])
chunks = build_chunks(load_documents(KB))
index = HybridIndex([BM25Index(chunks), VectorIndex(chunks)])

rag_agent  = Agent(llm, name="concepts", tools=[rag_tool(index)], system="Answer from the notes only. Cite sources.")
data_agent = Agent(llm, name="data", tools=conn.as_tools() + [calculator], system="Answer with tools. Never invent numbers.")'''),
    (M, "### TODO 1 - the report team\nCreate a supervisor over `rag_agent` and `data_agent`, then refine its output with `evaluator_optimizer`."),
    (C, '''report_team = make_supervisor(llm, [(rag_agent, "course concepts"), (data_agent, "student data")])

def make_report(q: str) -> str:
    draft = report_team.run(q).output
    # TODO: replace the next line with an evaluator_optimizer pass that improves `draft`
    return draft'''),
    (M, "### TODO 2 - the router"),
    (C, '''handlers = {"concept": lambda q: rag_agent.run(q).output,
            "data":    lambda q: data_agent.run(q).output,
            "report":  make_report}
def assistant(q):
    kind, ans = route(llm, q, handlers)
    return kind, ans

for q in ["What is hybrid search?",
          "Which student is best in Deep Learning?",
          "Write a report linking agent concepts and the Agentic AI course results"]:
    kind, ans = assistant(q); print(f"[{kind}] {q}\\n  -> {ans[:300]}\\n")'''),
    (M, "### TODO 3 - evaluation\nA tiny test-suite. Add 5 more cases, then run the same suite on two providers and compare."),
    (C, '''cases = [("Who has the highest Machine Learning grade?", "Amina"),
         ("What does RRF stand for?", "Reciprocal Rank Fusion"),
         ("What transports does MCP use?", "stdio")]
passed = 0
for q, must in cases:
    _, ans = assistant(q); ok = must.lower() in ans.lower(); passed += ok
    print("PASS" if ok else "FAIL", "-", q)
print(f"{passed}/{len(cases)}   (with LLM_MODEL=mock this is expected to fail: answers are fake)")'''),
    (M, "## Reflection questions\n1. Where could a prompt injection enter? (documents, DB rows, tool results)\n2. Which calls could be cached or parallelised to reduce cost?\n3. What would you log for observability (tokens, latency, tool errors, retrieved ids)?\n4. Which parts should stay deterministic code instead of an LLM?"),
    (C, "conn.close()"),
    ])

print("wrote", sorted(p.name for p in OUT.glob("*.ipynb")))
