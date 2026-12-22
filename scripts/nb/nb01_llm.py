from nb.common import M, C

NAME = "01_what_is_an_llm"
TITLE = "Step 1 - What is an LLM? (tokens, context window, usage and price)"
GOALS = ["Call an LLM from ANY provider (Azure, OpenRouter, Gemini, Groq, Ollama...), free ones included",
         "Understand messages, tokens, temperature and the context window",
         "Read the usage of a call and compute what it really costs (per call, per month)",
         "See the two limits that drive the rest of the course: the model is stateless and knows nothing about YOUR company"]

CELLS = [
    (M, """## The use case for the whole course
We are building the support chatbot of **NovaShop**, an online electronics shop. It must answer policy questions,
look up orders, handle refunds safely, and know when to call a human.
We start from zero: just the model."""),

    (M, """## 0. Which model am I talking to? (free options for students)
Every notebook calls `setup()`, which reads `.env`. You only need **one** key. All of these speak the same OpenAI-style API, so the code never changes:

| Provider | Cost | `LLM_MODEL` example |
|---|---|---|
| **OpenRouter** | free models (id ends in `:free`) | `openrouter:meta-llama/llama-3.3-70b-instruct:free` |
| **Gemini** (AI Studio) | free tier | `gemini:gemini-2.5-flash` |
| **Groq** | free tier, very fast | `groq:llama-3.3-70b-versatile` |
| **GitHub Models** | free with a GitHub token | `github:openai/gpt-4o-mini` |
| **Ollama** | free, runs on your laptop | `ollama:qwen2.5:7b` |
| Azure Foundry / OpenAI / Anthropic | paid | `azure`, `openai:gpt-4o-mini`, `anthropic:claude-sonnet-5-5` |

Free tiers hit rate limits. Chain them: `LLM_MODEL=groq,openrouter,ollama:qwen2.5:7b` tries each in order."""),
    (C, '''from agentic.llm import list_providers
list_providers()          # which free providers are configured, and where to get a key'''),
    (M, "OpenRouter's free catalogue changes often. Ask it which models are free *right now* (no key needed for this call):"),
    (C, '''from agentic.llm import list_openrouter_free
try:
    for m in list_openrouter_free(10): print(" ", m)
except Exception as e:
    print("(offline or blocked network)", e)'''),
    (M, """**Try it:** compare providers on the same question. Quality, speed and style differ, but your code is identical.
Providers you have no key for are skipped."""),
    (C, '''from agentic import get_llm
import time
question = "In one sentence, what is a hallucination in an LLM?"
for spec in ["openrouter:meta-llama/llama-3.3-70b-instruct:free", "groq", "gemini", "ollama:qwen2.5:7b"]:
    try:
        m = get_llm(spec); t = time.time()
        answer = m.ask(question)
        print(f"{m.spec:55} {time.time()-t:4.1f}s -> {answer[:120]}")
    except Exception as e:
        print(f"{spec:55} skipped ({str(e)[:50]})")'''),

    (M, """## 1. An LLM is a next-token predictor
It was trained on a huge amount of text to predict the next piece of text. Given a conversation, it writes a plausible continuation.
That is enough to follow instructions, write, summarise, classify and reason. It is **not** a database and **not** connected to your systems."""),
    (C, '''from agentic import Message
r = llm.chat([Message("user", "Write one friendly sentence welcoming a customer to an online electronics shop.")])
print(r.text)
print("usage:", r.usage)          # input / output tokens = what you pay for (section 3 explains it)'''),

    (M, """## 2. A conversation is a list of messages
Three roles: `system` (rules from the developer), `user` (the customer), `assistant` (the model). Everything the model sees is this list."""),
    (C, '''msgs = [Message("system", "You are NovaShop's support assistant. Answer in one short sentence."),
        Message("user", "Do you sell phone cases?")]
print(llm.chat(msgs).text)'''),

    (M, """## 3. Tokens: the unit of everything
Models do not read characters or words, they read **tokens** (word pieces). Tokens decide three things at once: **what you pay**, **how fast you get an answer**, and **how much fits in the context window**.

A rule of thumb for English is 4 characters per token, but it varies a lot with language and content. Let's see the real tokenizer (`tiktoken`, used by OpenAI and Azure models) next to the estimate."""),
    (C, '''from agentic.pricing import count_tokens
samples = {
    "short English":      "Where is my order?",
    "long word":          "Supercalifragilisticexpialidocious",
    "French":             "Où est ma commande ? Elle devait arriver hier.",
    "Arabic":             "أين طلبي؟ كان من المفترض أن يصل أمس.",
    "numbers + code":     "order_id=1002; total=249.00; tracking=UP778812",
    "emoji":              "Thanks so much 🙏🙏🙏",
}
print(f"{'sample':16} {'chars':>6} {'tokens':>7} {'chars/token':>12}   method")
for name, text in samples.items():
    n, method = count_tokens(text)
    print(f"{name:16} {len(text):>6} {n:>7} {len(text)/n:>12.1f}   {method[:28]}")'''),
    (M, """**What to notice:** non-English text, numbers and emoji use **more tokens per character**. A support bot in Arabic or French costs more and fills the context faster than the same bot in English.

> Install `tiktoken` (`pip install tiktoken`) for exact counts. Without it you see the 4-characters estimate for every row, so the ratios look flat."""),

    (M, """## 4. Reading the usage of a call
Every response tells you what it consumed. This is the number on your invoice."""),
    (C, '''r = llm.chat([Message("system", "You are NovaShop's support assistant. Be concise."),
              Message("user", "Explain in 3 bullet points how returns work for a customer.")])
u = r.usage
print(r.text, "\\n")
print("input tokens  (everything you SENT)    :", u.get("input"))
print("output tokens (everything it WROTE)    :", u.get("output"))
print("total                                  :", (u.get("input") or 0) + (u.get("output") or 0))
if not u.get("input"):
    print("\\n(this provider returned no usage, e.g. LLM_MODEL=mock: the next cells use estimates)")'''),
    (M, """### What does one call cost?
Providers charge **separately for input and output tokens**, and output is usually **3 to 5 times more expensive** per token (the model has to generate it one token at a time).

`cost = input_tokens x price_in / 1M  +  output_tokens x price_out / 1M`

The table in `agentic/pricing.py` is an *illustrative* snapshot (prices change, check your provider's page). Edit it with your real prices."""),
    (C, '''from agentic.pricing import cost, lookup, window
from agentic.notebook import approx_tokens

model = llm.spec                                   # e.g. azure:gpt-4.1-mini
pin, pout, win = lookup(model)
tin  = u.get("input")  or approx_tokens("You are NovaShop's support assistant. Be concise. Explain in 3 bullet points how returns work.")
tout = u.get("output") or approx_tokens(r.text)

print(f"model: {model}   price: {pin} EUR / 1M input, {pout} EUR / 1M output   window: {win:,} tokens")
print(f"this call : {tin} in + {tout} out = {cost(model, tin, tout) * 100:.4f} cents")
print(f"x 1,000   : {cost(model, tin, tout) * 1_000:.4f} EUR     x 100,000: {cost(model, tin, tout) * 100_000:,.2f} EUR")'''),
    (M, """### The same call on different models
A model is not just "better or worse", it is a **price / quality / speed trade-off**. Same 1,000 tokens in, 300 out:"""),
    (C, '''from agentic.pricing import PRICES
print(f"{'model':18} {'EUR / 1000 calls':>17} {'context window':>16}")
for name in sorted(PRICES, key=lambda k: cost(k, 1000, 300)):
    print(f"{name:18} {cost(name, 1000, 300) * 1000:>17.2f} {PRICES[name][2]:>16,}")'''),

    (M, """## 5. The context window: how much the model can see
The **context window** is the maximum number of tokens in **one call: your input AND the model's answer together**. Everything must fit: system prompt, the whole conversation so far, any documents you paste, the question, and room for the reply.

```
|<------------------------- context window (e.g. 128,000 tokens) ------------------------->|
| system prompt | conversation history | documents (RAG) | user question | [ reserved for the answer ] |
```

What happens when it overflows: the API returns an error, or (in some apps) the oldest messages are silently dropped and the bot *forgets*. Let's measure a realistic NovaShop request."""),
    (C, '''from agentic.pricing import print_context_report
from agentic.rag import load_documents
docs = load_documents(SHOP_KB)
kb_text = "\\n\\n".join(t for _, t in docs)

SYSTEM = "You are NovaShop's support assistant. Be concise, warm and professional. Ask for order number and e-mail. Never guess."
history = "\\n".join(["Customer: Hi, I ordered headphones.", "Bot: Happy to help! What is your order number?"] * 10)

print_context_report(llm.spec, {"system prompt": SYSTEM, "conversation history (20 msgs)": history,
                                "whole help center pasted": kb_text, "user question": "Do I pay return shipping?"},
                     reserve_output=1024)'''),
    (M, """**Two different limits** to keep apart:
- **Window size** (e.g. 128k or 1M tokens): *can it fit?*
- **Price and latency**, which grow with every token you send, **even when it fits**. A 1M-token window does not mean you should fill it.

Bigger windows also have a quality problem: models retrieve facts less reliably from the *middle* of a very long prompt ("lost in the middle")."""),

    (M, """## 6. Hidden costs you do not see in the prompt
Three things quietly multiply your bill. We measure each one."""),
    (C, '''# (a) The system prompt is re-sent on EVERY call
sys_tokens = approx_tokens(SYSTEM * 5)            # a realistic 5x longer production system prompt
calls = 100_000
print(f"(a) a {sys_tokens}-token system prompt x {calls:,} calls = {sys_tokens * calls / 1e6:.1f}M input tokens"
      f" = {cost(model, sys_tokens * calls):,.2f} EUR/month, before the customer says a word")

# (b) Chat history grows, so the LAST turn of a chat costs far more than the first
per_turn = 60                                      # tokens per message pair
print("\\n(b) the cost of one more chat turn grows linearly, the cost of the WHOLE chat grows quadratically:")
for turns in (1, 5, 10, 20, 40):
    total_in = sum(sys_tokens + per_turn * t for t in range(1, turns + 1))
    print(f"    {turns:>3} turns -> {total_in:>7,} input tokens sent in total = {cost(model, total_in, 80 * turns) * 100:.3f} cents")'''),
    (C, '''# (c) Output tokens are slower AND pricier: measure latency against the length of the answer
import time
for words in (10, 60, 200):
    t = time.time()
    rr = llm.chat([Message("user", f"Describe a good customer-support reply in about {words} words.")], max_tokens=600)
    dt = time.time() - t
    out = rr.usage.get("output") or approx_tokens(rr.text)
    print(f"asked ~{words:>3} words -> {out:>4} output tokens, {dt:4.1f}s, "
          f"{cost(model, 20, out) * 100:.4f} cents")
print("\\nRule: shorter answers are cheaper AND faster. `max_tokens` and a 'be concise' instruction are cost controls.")'''),
    (M, """### Ways to reduce the bill (preview of the next notebooks)
| Lever | Saves | Where in the course |
|---|---|---|
| Shorter, sharper system prompt | input on every call | step 2 |
| Keep the last N turns / summarise old ones | input grows slower | step 3 |
| **RAG**: send 3 passages, not the whole knowledge base | input, a lot | steps 4-5 |
| Cheaper model for easy tasks (classification, routing) | price per token | steps 6, 9 |
| `max_tokens`, "answer in 2 sentences" | output tokens and latency | now |
| Prompt caching (provider feature: repeated prefix is billed lower) | repeated input | provider docs |
| Free tier / local model | everything, but rate limits or slower | now |"""),

    (M, """## 7. Temperature = randomness
`temperature=0`: almost always the same answer (good for support). Higher: more varied (good for slogans).
*Note: some Foundry reasoning models ignore temperature; the adapter handles that.*"""),
    (C, '''for t in (0.0, 1.0):
    print(f"temperature={t}")
    for _ in range(3):
        print("  -", llm.ask("Give me a slogan for an online electronics shop, 6 words max.", temperature=t))'''),

    (M, """## 8. Limit #1: the model is stateless
Each call starts from nothing. "Memory" is **you** sending the previous messages again, and paying for them again (section 6b)."""),
    (C, '''print("Without history:")
print(llm.ask("What is my name and which order is late?"))

history = [Message("user", "Hi, I'm Sam and my order 1002 is late.")]
history.append(llm.chat(history).message)
history.append(Message("user", "What is my name and which order is late?"))
print("\\nWith history:")
print(llm.chat(history).text)'''),

    (M, """## 9. Limit #2: it does not know your company
The model has never seen NovaShop's policies. Watch what it does when asked."""),
    (C, 'print(llm.ask("What is NovaShop\'s return policy for headphones? Be specific, with numbers."))'),
    (M, """**It sounds confident and is invented** (a *hallucination*). A support bot that invents a refund policy is a liability.

> Two problems, two solutions we will build:
> 1. How do we **talk to the model well**? -> prompting and structured outputs (step 2)
> 2. How do we give it **our knowledge and our systems** within a budget of tokens? -> context, RAG, tools (steps 3 to 9)

## Why this matters
Every architecture decision in this course is also a **token decision**. If you can read a usage object and estimate a monthly bill, you can compare a prompt, a RAG pipeline and an agent with numbers instead of feelings."""),

    (M, """---
# Exercises
⬜ = to do, ✅ = works. Nothing crashes while you are unfinished.

## Exercise 1 - Price a conversation (guided)
Write `chat_cost(model, system_tokens, turns, tokens_per_turn, answer_tokens)`: the **total EUR of a whole chat** where the full history is re-sent each turn.
Turn `t` sends `system_tokens + t * tokens_per_turn` input tokens and receives `answer_tokens` output tokens."""),
    (C, '''from agentic.notebook import check, safe, score
from agentic.pricing import cost

def chat_cost(model, system_tokens, turns, tokens_per_turn, answer_tokens):
    # TODO: loop t = 1..turns, add cost(model, input_tokens_of_turn_t, answer_tokens)
    return None

val = safe(chat_cost, "gpt-4o-mini", 500, 10, 100, 80)
print("10-turn chat on gpt-4o-mini:", val)
check("returns a number", isinstance(val, float))
check("matches the manual calculation", val is not None and abs(val - sum(cost("gpt-4o-mini", 500 + t * 100, 80) for t in range(1, 11))) < 1e-9,
      "turn t input = system_tokens + t * tokens_per_turn")
check("a 20-turn chat costs MORE than 2x a 10-turn chat (history is re-sent)",
      (safe(chat_cost, "gpt-4o-mini", 500, 20, 100, 80) or 0) > 2 * (val or 1))'''),
    (M, """## Exercise 2 - Will it fit? (guided)
Write `fits(model, parts, reserve_output)` that returns `True` when all the parts (a dict name -> text) plus the reserved answer fit in the model's context window. Use `count_tokens` and `window`. Then find, for `gpt-4o-mini` (128k window), **how many copies of the help center** can be pasted before it overflows."""),
    (C, '''from agentic.pricing import count_tokens, window

def fits(model, parts, reserve_output=1024):
    # TODO: total = sum of count_tokens(text, model)[0] for each part + reserve_output; compare with window(model)
    return None

check("small prompt fits", safe(fits, "gpt-4o-mini", {"q": "hello"}) is True)
check("huge prompt does not fit", safe(fits, "gpt-4o-mini", {"q": "word " * 200_000}) is False, "200k words is far above 128k tokens")

copies = 0
# TODO: increase `copies` while fits("gpt-4o-mini", {"kb": kb_text * (copies + 1)}) stays True
print("max copies of the help center in 128k tokens:", copies)
check("found the limit (more than 10 copies)", copies > 10, "kb_text is about 1,000 tokens")'''),
    (M, """## Exercise 3 - Cheaper bot, same quality? (open, with numbers)
A shop expects **50,000 conversations a month**, each with about 6 calls of 1,500 input and 200 output tokens.
1. Compute the monthly bill for `gpt-4.1-mini`, `gpt-4o`, and a free-tier model.
2. Decide which one you would pick for (a) classifying the message, (b) writing the final answer to an angry customer. Justify with a number AND a quality argument."""),
    (C, '''CALLS_PER_MONTH = 50_000 * 6
bills = {}
# TODO: bills["gpt-4.1-mini"] = monthly(...); do the same for "gpt-4o" and "free-tier"   (from agentic.pricing import monthly)
for name, eur in bills.items():
    print(f"{name:14} {eur:>10,.0f} EUR / month")
check("computed the 3 bills", len(bills) == 3)
check("gpt-4o is the most expensive of the three", len(bills) == 3 and max(bills, key=bills.get) == "gpt-4o")
check("free-tier costs 0", bills.get("free-tier") == 0)'''),
    (C, '''DECISION = "TODO: (a) which model for classification and why? (b) which for the angry customer and why? Quote the EUR numbers."
check("wrote a decision", not DECISION.startswith("TODO"))
check("the decision quotes at least one number", any(ch.isdigit() for ch in DECISION))
score()'''),
]
