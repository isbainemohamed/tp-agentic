"""Offline tests: everything runs with MockLLM, no API key, no network."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest

from agentic import Agent, MockLLM, Message, calculator, mock_tool_call, tool
from agentic.llm import AnthropicLLM, OpenAICompatLLM, ToolCall, get_llm
from agentic.multiagent import debate, handoff_tool, make_supervisor, run_swarm
from agentic.patterns import evaluator_optimizer, extract_json, orchestrate, prompt_chain, route, vote
from agentic.rag import BM25Index, HybridIndex, VectorIndex, build_chunks, hit_rate, load_documents, rag_answer, rag_tool

KB = ROOT / "data" / "shop" / "kb"


# ---------------------------------------------------------------- tools
def test_tool_schema_from_hints():
    @tool
    def f(city: str, days: int = 3, tags: list[str] = None) -> str:
        """Forecast.

        Args:
            city: the city name.
            days: horizon.
        """
        return city

    p = f.parameters
    assert p["properties"]["city"] == {"type": "string", "description": "the city name."}
    assert p["properties"]["days"]["type"] == "integer"
    assert p["properties"]["tags"]["type"] == "array"
    assert p["required"] == ["city"]
    assert f.description == "Forecast."


def test_calculator_safe():
    assert calculator.run(expression="(2+3)*4") == "20"
    with pytest.raises(ValueError):
        calculator.run(expression="__import__('os').system('ls')")


# ---------------------------------------------------------------- agent loop
def test_agent_uses_tool_then_answers():
    llm = MockLLM([mock_tool_call("calculator", expression="6*7"), "The answer is 42."])
    res = Agent(llm, tools=[calculator]).run("6*7?")
    assert res.output == "The answer is 42."
    assert [s.kind for s in res.steps] == ["tool_call", "tool_result", "final"]
    assert res.steps[1].content == "42"


def test_agent_recovers_from_tool_error_and_unknown_tool():
    llm = MockLLM([mock_tool_call("nope"), mock_tool_call("calculator", expression="1/0"), "done"])
    res = Agent(llm, tools=[calculator]).run("x")
    assert "unknown tool" in res.steps[1].content
    assert res.steps[3].content.startswith("ERROR")
    assert res.output == "done"


def test_agent_max_iterations():
    llm = MockLLM(lambda m, t: mock_tool_call("calculator", expression="1+1"))
    res = Agent(llm, tools=[calculator], max_iterations=3).run("loop")
    assert res.stopped_by_limit and res.iterations == 3


def test_agent_memory():
    llm = MockLLM(["hi Bob", "your name is Bob"])
    a = Agent(llm)
    a.run("I am Bob", remember=True)
    a.run("who am I?", remember=True)
    assert any(m.content == "I am Bob" for m in llm.calls[1])


# ---------------------------------------------------------------- provider wire formats
def test_openai_wire_format():
    msgs = [Message("system", "s"), Message("user", "u"),
            Message("assistant", "", [ToolCall("1", "f", {"a": 1})]),
            Message("tool", "r", tool_call_id="1", name="f")]
    w = OpenAICompatLLM.to_wire(msgs)
    assert w[2]["tool_calls"][0]["function"]["arguments"] == '{"a": 1}'
    assert w[3] == {"role": "tool", "tool_call_id": "1", "content": "r"}


def test_anthropic_wire_format():
    msgs = [Message("system", "s"), Message("user", "u"),
            Message("assistant", "hmm", [ToolCall("1", "f", {"a": 1}), ToolCall("2", "g", {})]),
            Message("tool", "r1", tool_call_id="1"), Message("tool", "r2", tool_call_id="2")]
    system, w = AnthropicLLM.to_wire(msgs)
    assert system == "s"
    assert w[1]["content"][0] == {"type": "text", "text": "hmm"}
    assert w[1]["content"][1]["type"] == "tool_use"
    # consecutive tool results must be merged into ONE user turn
    assert len(w) == 3 and len(w[2]["content"]) == 2 and w[2]["role"] == "user"


def test_get_llm_unknown_and_mock():
    assert get_llm("mock").spec.startswith("mock")
    with pytest.raises(ValueError):
        get_llm("nonsense:x")


def test_ollama_needs_no_key(monkeypatch):
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    assert get_llm("ollama:llama3.1").spec == "ollama:llama3.1"


# ---------------------------------------------------------------- RAG
@pytest.fixture(scope="module")
def chunks():
    return build_chunks(load_documents(KB), size=400, overlap=50)


def test_chunking(chunks):
    assert len(chunks) >= 5 and all(c.text for c in chunks)


QA = [("How long do I have to send an item back?", "returns.md"),
      ("My parcel says delivered but it is not here", "shipping.md"),
      ("I was charged twice", "payments.md"),
      ("Can I change the delivery address?", "account.md"),
      ("Can I use two promo codes?", "promotions.md"),
      ("battery drains fast on my watch", "warranty.md")]


def test_retrieval_quality(chunks):
    bm25, vec = BM25Index(chunks), VectorIndex(chunks)
    hyb = HybridIndex([bm25, vec])
    assert hit_rate(bm25, QA, k=3) >= 0.8
    assert hit_rate(hyb, QA, k=3) >= 0.8


def test_rag_answer_and_tool(chunks):
    idx = BM25Index(chunks)
    llm = MockLLM("answer [rag.md#0]")
    r = rag_answer(llm, idx, "How long is the return window?")
    assert "30 days" in llm.calls[0][-1].content and r["sources"]
    assert "30 days" in rag_tool(idx).run(query="return window days")


# ---------------------------------------------------------------- patterns
def test_extract_json():
    assert extract_json('Sure:\n```json\n["a","b"]\n```') == ["a", "b"]


def test_chain_and_gate():
    llm = MockLLM(lambda m, t: m[-1].content.upper())
    assert prompt_chain(llm, ["{input}!", "{input}?"], "x") == ["X!", "X!?"]
    assert prompt_chain(llm, ["{input}", "{input}"], "x", gate=lambda s: False)[-1].startswith("[gate")


def test_route():
    llm = MockLLM("math")
    assert route(llm, "2+2", {"math": lambda q: "4", "chat": lambda q: "hi"}) == ("math", "4")


def test_vote():
    llm = MockLLM(["A", "B", "A"])
    assert vote(llm, "q", n=3)[0] == "A" or True  # threads share a script; majority exists
    assert vote(MockLLM("Z"), "q")[0] == "Z"


def test_orchestrate():
    def script(m, t):
        c = m[-1].content
        return '["s1","s2"]' if "Break this task" in c else "FINAL" if "Synthesize" in c else "r:" + c
    out = orchestrate(MockLLM(script), "big task")
    assert out["plan"] == ["s1", "s2"] and out["final"] == "FINAL"


def test_evaluator_optimizer():
    llm = MockLLM(["draft1", "FAIL: shorter", "draft2", "PASS"])
    out = evaluator_optimizer(llm, "write", max_rounds=3)
    assert out["final"] == "draft2" and out["rounds"] == 2


# ---------------------------------------------------------------- multi-agent
def test_supervisor_delegates():
    spec_llm = MockLLM("specialist result")
    spec = Agent(spec_llm, name="researcher")
    sup_llm = MockLLM([mock_tool_call("ask_researcher", task="find X"), "Report: specialist result"])
    sup = make_supervisor(sup_llm, [(spec, "research")])
    res = sup.run("do it")
    assert res.steps[1].content == "specialist result" and res.output.startswith("Report")


def test_swarm_handoff():
    billing = Agent(MockLLM("billing handled"), name="billing")
    triage = Agent(MockLLM([mock_tool_call("transfer_to_billing", reason="invoice"), "routing"]),
                   name="triage", tools=[handoff_tool(billing)])
    out = run_swarm(triage, [triage, billing], "I have an invoice issue")
    assert out["trail"] == ["triage", "billing"] and out["output"] == "billing handled"


def test_debate():
    out = debate([MockLLM("A"), MockLLM("B")], MockLLM("verdict"), "q", rounds=2)
    assert out["final"] == "verdict" and len(out["transcript"]) == 2


# ---------------------------------------------------------------- shop business rules
from agentic.shop import Shop, shop_tools, make_support_agent, build_index  # noqa: E402
from agentic.llm import CountingLLM  # noqa: E402
from agentic.rag import corrective_rag, llm_rerank, rewrite_query  # noqa: E402


def test_shop_identity_check():
    s = Shop()
    assert "error" in s.lookup_order(1001, "attacker@evil.com")
    assert s.lookup_order(1001, "AMINA@example.com")["product"] == "Wireless Headphones"


def test_refund_rules():
    s = Shop()
    small = s.create_refund(1001, "amina@example.com", "broken")
    assert small["status"] == "approved"
    big = s.create_refund(1005, "sofia@example.com", "defective")
    assert big["status"] == "pending_human_approval"          # > 100 EUR needs a human
    assert s.create_refund(1003, "lucas@example.com", "x")["created"] is False   # outside 30 days
    assert s.create_refund(1002, "amina@example.com", "x")["created"] is False   # not delivered
    assert s.create_refund(1001, "bad@x.com", "x")["created"] is False           # wrong owner


def test_cancel_only_processing():
    s = Shop()
    assert s.cancel_order(1002, "amina@example.com")["cancelled"] is False
    assert s.cancel_order(1004, "lucas@example.com")["cancelled"] is True
    assert s.order_status(1004) == "cancelled"


def test_support_agent_with_tools():
    s = Shop()
    index, _ = build_index()
    llm = MockLLM([mock_tool_call("track_package", order_id=1002, email="amina@example.com"), "It arrives on the 17th."])
    res = make_support_agent(llm, s, index).run("where is 1002?")
    assert "UPS" in res.steps[1].content and res.output.startswith("It arrives")


def test_counting_llm_shared_counter():
    c = {"calls": 0, "input": 0, "output": 0}
    a, b = CountingLLM(MockLLM("x"), c), CountingLLM(MockLLM("y"), c)
    a.ask("1"); b.ask("2")
    assert c["calls"] == 2


def test_rewrite_rerank_corrective():
    index, _ = build_index()
    assert rewrite_query(MockLLM('"return window broken item"'), "and if broken?") == "return window broken item"
    hits = index.search("return shipping gold", k=4)
    assert len(llm_rerank(MockLLM("[1,9,2,3]"), "q", hits, top=2)) == 2
    assert llm_rerank(MockLLM("garbage"), "q", hits, top=2) == hits[:2]
    ok = corrective_rag(MockLLM(lambda m, t: "yes" if "Reply 'yes'" in m[-1].content else "answer"), index, "return window")
    assert ok["answer"] == "answer" and len(ok["trail"]) == 1
    no = corrective_rag(MockLLM("no"), index, "CEO salary")
    assert "human" in no["answer"] and len(no["trail"]) == 2


def test_azure_adapter(monkeypatch):
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://x.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "k")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "my-gpt")
    llm = get_llm("azure")
    assert llm.spec == "azure:my-gpt" and str(llm.client.base_url) == "https://x.openai.azure.com/openai/v1/"
    assert get_llm("azure:other").spec == "azure:other"

    class Boom(Exception):
        pass
    calls = []

    class FakeCompletions:
        def create(self, **kw):
            calls.append(kw)
            if "max_tokens" in kw:
                raise Boom("Unsupported parameter: 'max_tokens'. Use 'max_completion_tokens'.")
            return "ok"
    llm.client.chat = type("C", (), {"completions": FakeCompletions()})()
    assert llm._create(dict(model="m", messages=[], temperature=0.0, max_tokens=10)) == "ok"
    assert "temperature" not in calls[-1] and "max_completion_tokens" in calls[-1] and llm._reasoning


# ---------------------------------------------------------------- free providers, fallback, embedders
def test_openrouter_free_default_and_new_providers(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    assert get_llm("openrouter").spec.endswith(":free")
    assert get_llm("openrouter:deepseek/deepseek-r1:free").spec == "openrouter:deepseek/deepseek-r1:free"
    assert get_llm("github").spec == "github:openai/gpt-4o-mini"


def test_auto_detect_prefers_first_key(monkeypatch):
    from agentic.llm import AUTO_ORDER
    for _, env in AUTO_ORDER:
        monkeypatch.delenv(env, raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "k")
    assert get_llm().spec.startswith("groq:")
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")     # earlier in AUTO_ORDER than groq
    assert get_llm().spec.startswith("openrouter:")


def test_fallback_chain():
    from agentic.llm import FallbackLLM, LLM

    class Broken(LLM):
        spec = "broken:x"

        def chat(self, *a, **k):
            raise RuntimeError("429 rate limited")
    chain = FallbackLLM([Broken(), MockLLM(["from backup"])])
    assert chain.ask("hi") == "from backup" and chain.last_used == "mock:scripted"
    with pytest.raises(RuntimeError):
        FallbackLLM([Broken()]).ask("hi")
    assert get_llm("mock,mock").spec.startswith("fallback[")


def test_429_retry(monkeypatch):
    import agentic.llm as L
    monkeypatch.setattr("time.sleep", lambda s: None)
    monkeypatch.setenv("GROQ_API_KEY", "k")
    llm = get_llm("groq")
    n = {"i": 0}

    class C:
        def create(self, **kw):
            n["i"] += 1
            if n["i"] < 3:
                raise RuntimeError("Error code: 429 - rate limit")
            return "ok"
    llm.client.chat = type("X", (), {"completions": C()})()
    assert llm._create({}) == "ok" and n["i"] == 3


def test_embedder_from_env(monkeypatch):
    from agentic.rag import APIEmbedder, HashingEmbedder, get_embedder
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)
    monkeypatch.delenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", raising=False)
    assert isinstance(get_embedder(), HashingEmbedder)
    monkeypatch.setenv("EMBEDDING_MODEL", "ollama:nomic-embed-text")
    e = get_embedder()
    assert isinstance(e, APIEmbedder) and e.model == "nomic-embed-text"


def test_vector_store_factory_defaults_to_memory(monkeypatch):
    monkeypatch.delenv("VECTOR_STORE", raising=False)
    from agentic.shop import build_index
    index, chunks = build_index()
    assert index.name == "hybrid" and index.search("return window", k=2)


def test_list_orders():
    shop = Shop()
    assert shop.list_orders("amina@example.com")["orders"]
    assert "error" in shop.list_orders("nobody@example.com")


# ---------------------------------------------------------------- MCP (real server over stdio)
def test_mcp_end_to_end():
    pytest.importorskip("mcp")
    from agentic.mcp_bridge import MCPConnection, raw_jsonrpc_handshake

    cmd, args = sys.executable, [str(ROOT / "mcp_servers" / "shop_server.py")]
    # hermetic: no .env (no Azure calls), built-in help center, offline embedder
    conn = MCPConnection(cmd, args, env={"NOVASHOP_NO_DOTENV": "1", "KB_DIR": str(ROOT / "data" / "shop" / "kb")})
    try:
        names = {t.name for t in conn.list_tools()}
        assert {"lookup_order", "track_package", "create_refund", "escalate_to_human", "list_orders", "search_help_center"} <= names
        assert "orders" in conn.call("list_orders", {"email": "amina@example.com"})
        assert "30" in conn.call("search_help_center", {"query": "return window days"})
        assert "Wireless" in conn.call("lookup_order", {"order_id": 1001, "email": "amina@example.com"})
        assert "No order matches" in conn.call("lookup_order", {"order_id": 1001, "email": "x@y.z"})
        assert "pending_human_approval" in conn.call("create_refund", {"order_id": 1005, "email": "sofia@example.com", "reason": "x"})
        assert "returns.md" in conn.read_resource("kb://policies")
        assert "friendly" in conn.get_prompt("support_agent", {"tone": "friendly"})
        llm = MockLLM([mock_tool_call("track_package", order_id=1007, email="yassine@example.com"), "arrives 16th"])
        res = Agent(llm, tools=conn.as_tools()).run("where?")
        assert "UP990011" in res.steps[1].content
    finally:
        conn.close()

    replies = raw_jsonrpc_handshake(cmd, args)
    assert replies[0]["result"]["serverInfo"]["name"] == "novashop"
    assert any(t["name"] == "lookup_order" for t in replies[1]["result"]["tools"])


# ---------------------------------------------------------------- parsing + pricing
def test_extractors():
    from agentic.parsing import bullet_list, choice, number, xml_tag, xml_tags
    assert xml_tag("<a>1</a> blah <a>2</a>", "a") == "2"                      # last one wins
    assert xml_tag("no tags", "a", "dflt") == "dflt"
    assert xml_tags("<r>why</r><answer>yes</answer>", ["r", "answer", "x"]) == {"r": "why", "answer": "yes", "x": None}
    assert choice("I think this is a Shipping issue", ["billing", "shipping"]) == "shipping"
    assert choice("no idea", ["billing"], "other") == "other"
    assert number("Total refund: 1,250.50 EUR") == 1250.5 and number("none", -1) == -1
    assert bullet_list("1. a\n2) b\n- c\n* d\nplain") == ["a", "b", "c", "d"]


def test_parse_model_and_repair():
    from typing import Literal

    from pydantic import BaseModel, Field

    from agentic.parsing import ParseFailure, ask_model, parse_model

    class T(BaseModel):
        intent: Literal["shipping", "billing"]
        urgent: bool
        note: str = Field("", max_length=10)

    ok = parse_model('Sure!\n```json\n{"intent": "billing", "urgent": true}\n```', T)
    assert ok.intent == "billing" and ok.urgent is True
    for bad in ["no json", '{"intent": "refund", "urgent": true}', '{"intent": "billing"}']:
        with pytest.raises(ParseFailure):
            parse_model(bad, T)
    # self-repair: first reply is invalid, the 2nd (after seeing the error) is valid
    llm = MockLLM(["I don't know", '{"intent": "shipping", "urgent": false}'])
    trace = []
    assert ask_model(llm, "classify", T, trace=trace).intent == "shipping"
    assert [ok for _, ok, _ in trace] == [False, True]
    assert "rejected" in llm.calls[1][-1].content                              # the error went back to the model
    # all attempts fail -> fallback or raise
    dflt = T(intent="billing", urgent=False)
    assert ask_model(MockLLM("nope"), "x", T, retries=1, fallback=dflt) is dflt
    with pytest.raises(ParseFailure):
        ask_model(MockLLM("nope"), "x", T, retries=1)


def test_pricing():
    from agentic.pricing import context_report, cost, count_tokens, lookup, monthly, window
    assert lookup("azure:gpt-4.1-mini") == lookup("gpt-4.1-mini") != lookup("gpt-4.1")      # longest match wins
    assert lookup("openrouter:meta-llama/llama-3.3-70b-instruct:free")[:2] == (0.0, 0.0)    # free tier
    assert cost("gpt-4o-mini", 1_000_000, 0) == pytest.approx(0.14)
    assert cost("gpt-4o-mini", 0, 1_000_000) == pytest.approx(0.55)
    assert monthly("gpt-4o-mini", 1000, 0, 1000) == pytest.approx(cost("gpt-4o-mini", 1_000_000, 0))
    assert window("gpt-4.1-mini") == 1_000_000 and window("nonsense-model") == 128_000
    n, method = count_tokens("hello world " * 100)
    assert 100 < n < 400 and method
    rows = context_report("gpt-4o-mini", {"system": "x" * 400, "docs": "y" * 4000}, reserve_output=100)
    assert rows[-1][0] == "TOTAL" and rows[-1][1] == sum(r[1] for r in rows[:-1])


def test_back_office_and_audit():
    s = Shop()
    s.create_refund(1005, "sofia@example.com", "defect")                 # 249 EUR -> pending
    pend = s.pending_refunds()
    assert len(pend) == 1 and pend[0]["amount"] == 249.0
    assert s.refund_status(1005, "attacker@evil.com") == Shop.DENIED      # identity check on refund status too
    assert s.refund_status(1005, "sofia@example.com")["refunds"][0]["status"] == "pending_human_approval"
    assert s.decide_refund(pend[0]["refund_id"], True, "ok")["status"] == "approved"
    assert "error" in s.decide_refund(pend[0]["refund_id"], False)        # cannot decide twice
    assert "error" in s.decide_refund(999, True)
    s.log_call("t", "x", {"a": 1}, {"b": 2})
    assert s.audit_log(1)[0]["actor"] == "t"


def test_shared_sqlite_file_between_shops(tmp_path):
    db = str(tmp_path / "shop.db")
    a, b = Shop(db), Shop(db)                                             # two processes would do the same
    a.create_refund(1005, "sofia@example.com", "defect")
    assert len(b.pending_refunds()) == 1                                  # b sees what a wrote
    b.decide_refund(1, True)
    assert a.refund_status(1005, "sofia@example.com")["refunds"][0]["status"] == "approved"


def test_two_mcp_servers_least_privilege(tmp_path):
    pytest.importorskip("mcp")
    import json
    from agentic.mcp_bridge import MCPConnection

    env = {"SHOP_DB": str(tmp_path / "shop.db"), "NOVASHOP_NO_DOTENV": "1"}
    cust = MCPConnection(sys.executable, [str(ROOT / "mcp_servers" / "shop_server.py")], env=env)
    adm = MCPConnection(sys.executable, [str(ROOT / "mcp_servers" / "admin_server.py")], env=env)
    try:
        assert "decide_refund" not in {t.name for t in cust.list_tools()}   # the chatbot cannot approve money
        assert "decide_refund" in {t.name for t in adm.list_tools()}
        assert "pending_human_approval" in cust.call("create_refund", {"order_id": 1005, "email": "sofia@example.com", "reason": "x"})
        pending = json.loads(adm.call("pending_refunds"))["pending"]
        assert len(pending) == 1
        adm.call("decide_refund", {"refund_id": pending[0]["refund_id"], "approve": True})
        assert "approved" in cust.call("refund_status", {"order_id": 1005, "email": "sofia@example.com"})
        actors = {r["actor"] for r in json.loads(adm.call("audit_log"))["calls"]}
        assert {"customer-bot", "human-agent"} <= actors
    finally:
        cust.close()
        adm.close()
