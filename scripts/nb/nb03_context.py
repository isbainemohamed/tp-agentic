from nb.common import M, C

NAME = "03_context_window"
TITLE = "Step 3 - The context window (and why we need RAG)"
GOALS = ["Understand what the context window is and what fills it", "Manage chat history", "See why stuffing the whole knowledge base in the prompt does not scale"]

CELLS = [
    (M, """## 1. The context window
The model only knows what is **inside the prompt right now**: system prompt + conversation history + any documents + your question + (space for) its answer.
That space is limited (tens of thousands to a few million tokens depending on the model) and **you pay for every token, on every call**."""),
    (M, "## 2. Chat history grows with every turn\nEach call re-sends the whole conversation. Let's measure it."),
    (C, '''from agentic import Message
from agentic.notebook import approx_tokens
SYSTEM = "You are NovaShop's support assistant. Be concise."
history = []

def chat(user_text, keep_last=None):
    history.append(Message("user", user_text))
    visible = history if keep_last is None else history[-keep_last:]
    sent = [Message("system", SYSTEM)] + visible
    r = llm.chat(sent)
    history.append(r.message)
    return r.text, sum(approx_tokens(m.content) for m in sent)

turns = ["Hi, I ordered headphones.", "They arrived yesterday.", "The left side has no sound.",
         "I tried another cable.", "Can I return them?", "How long does the refund take?"]
for i, t in enumerate(turns, 1):
    _, tokens = chat(t)
    print(f"turn {i}: ~{tokens:4d} tokens sent to the model")'''),
    (M, "The input grows every turn, so cost per turn grows. Long chats also hit the limit. Common fixes:\n\n**a) Keep only the last N messages** (cheap, but forgets early facts)."),
    (C, '''history.clear()
for i, t in enumerate(turns, 1):
    _, tokens = chat(t, keep_last=4)
    print(f"turn {i}: ~{tokens:4d} tokens (last 4 messages only)")'''),
    (M, "**b) Summarise old turns** into a short note and keep recent ones verbatim (keeps facts, costs one extra call)."),
    (C, '''def summarise(msgs):
    text = "\\n".join(f"{m.role}: {m.content}" for m in msgs)
    return llm.ask("Summarise this support conversation in 3 bullet points, keeping order numbers and decisions:\\n" + text)
note = summarise(history[:-4])
compact = [Message("system", SYSTEM + "\\nConversation so far:\\n" + note)] + history[-4:]
print(note); print("\\n~tokens now:", sum(approx_tokens(m.content) for m in compact))'''),
    (M, "## 3. Idea: put the whole knowledge base in the prompt\nOur help center is small. Let's try it."),
    (C, '''from agentic.rag import load_documents
docs = load_documents(SHOP_KB)
kb_text = "\\n\\n".join(f"# {name}\\n{text}" for name, text in docs)
kb_tokens = approx_tokens(kb_text)
print(f"{len(docs)} articles = ~{kb_tokens} tokens")
q = "I'm a gold member and my headphones arrived broken. Do I pay return shipping?"
print(llm.ask(f"Answer using ONLY these help-center articles.\\n\\n{kb_text}\\n\\nQuestion: {q}"))'''),
    (M, "It works at this size. Now look at what it costs when the company is real."),
    (C, '''PRICE_PER_M_INPUT = 0.15      # EUR per 1M input tokens - EDIT with your model's price (free tiers: 0.0)
CONVERSATIONS_PER_MONTH = 100_000
print(f"{'articles':>10} {'tokens/call':>12} {'fits in 128k?':>14} {'EUR / month':>12}")
for n_articles in (6, 100, 1_000, 10_000):
    tokens = kb_tokens / len(docs) * n_articles
    cost = tokens * CONVERSATIONS_PER_MONTH / 1e6 * PRICE_PER_M_INPUT
    print(f"{n_articles:>10} {tokens:>12,.0f} {'yes' if tokens < 128_000 else 'NO':>14} {cost:>12,.0f}")'''),
    (M, """## 4. Why "stuff everything" fails
| Problem | Effect |
|---|---|
| Does not fit | 10,000 articles exceed any window |
| Cost | you pay for the whole KB on every message |
| Latency | more input = slower answers |
| Accuracy | models miss details buried in a huge prompt ("lost in the middle") |
| Freshness | one changed article means re-sending everything |

**We only need the 2 or 3 relevant paragraphs for each question.** Finding them is a search problem.

> That is **RAG: Retrieval-Augmented Generation**. Search first, then put only the relevant passages in the context. Next notebook.

## Why this matters
Every design choice from now on (RAG, tools, multi-agent) is partly a **cost and context** decision. If you can estimate tokens, you can estimate your bill before you build."""),

    (M, """---
# Exercises
⬜ = to do, ✅ = works. Nothing crashes while you are unfinished.

## Exercise 1 - Build a token budget (guided)
Write `trim_to_budget(history, max_tokens)` that keeps the **most recent** messages whose total `approx_tokens` fits the budget. Unlike `keep_last=4`, it adapts to long messages."""),
    (C, '''from agentic.notebook import check, safe, score, approx_tokens
from agentic import Message

def trim_to_budget(msgs, max_tokens):
    # TODO: walk the list from the NEWEST message to the oldest, add messages while the total stays <= max_tokens,
    #       then return them in the ORIGINAL order.
    return msgs

demo = [Message("user", "a" * 400), Message("assistant", "b" * 400), Message("user", "c" * 40), Message("assistant", "d" * 40)]
out = safe(trim_to_budget, demo, 30) or []
print([m.content[0] for m in out], "~", sum(approx_tokens(m.content) for m in out), "tokens")
check("result fits the budget", sum(approx_tokens(m.content) for m in out) <= 30, "you are probably returning everything")
check("keeps the newest messages", [m.content[0] for m in out] == ["c", "d"], "iterate with reversed(msgs)")
check("keeps the original order", [m.content[0] for m in out] == sorted(m.content[0] for m in out))
check("empty budget -> empty list", safe(trim_to_budget, demo, 0) == [])'''),
    (M, """## Exercise 2 - The forgetting test (guided)
Trimming saves tokens, but what does the bot **forget**? Run a conversation where the order number is given in turn 1 and asked about in turn 6, once with `keep_last=2` and once with the summary approach from the notebook. Fill in the table honestly."""),
    (C, '''facts = ["Hi, my order number is 1002 and my e-mail is amina@example.com.", "The parcel is a pair of headphones.",
         "It was supposed to arrive Monday.", "I checked the neighbours.", "Nothing at the post office either.",
         "So, what is my order number?"]
history.clear()
for t in facts[:-1]:
    chat(t, keep_last=2)
answer_trim, tokens_trim = chat(facts[-1], keep_last=2)
print("keep_last=2 ->", answer_trim[:100], f"(~{tokens_trim} tokens)")

# TODO: repeat with the summary approach (summarise() then send note + last 2 messages) and store the reply in answer_sum
answer_sum = "TODO"
print("summary     ->", answer_sum[:100])

remembers_trim = "1002" in answer_trim            # with a real model this is False: the number was trimmed away
remembers_sum = "1002" in answer_sum
check("filled the summary variant", answer_sum != "TODO")
check("summary remembers the order number (real model)", remembers_sum, "does your summarise() prompt say to keep order numbers?")
check("you understand the trade-off: trimming forgot it", remembers_trim is False or answer_sum == "TODO", "if trimming ALSO remembers, make the conversation longer")'''),
    (M, """## Exercise 3 - Your own cost model (open, with numbers)
A manager asks: *"Can we just put the whole help center in the prompt?"* Use your numbers, not mine.

Fill the 4 variables (use your provider's real price, or a free tier = 0, and think about a real shop), then the check tells you which approach wins."""),
    (C, '''ARTICLES            = None      # TODO: how many help-center articles will the real shop have?
CONVERSATIONS_MONTH = None      # TODO: conversations per month (a small shop: 2_000, a big one: 500_000)
PRICE_PER_M         = None      # TODO: EUR per 1M input tokens of YOUR model
RAG_TOKENS_PER_CALL = 1_200     # about 3 retrieved passages + question; you may change it

if None not in (ARTICLES, CONVERSATIONS_MONTH, PRICE_PER_M):
    per_article = kb_tokens / len(docs)
    stuff = per_article * ARTICLES * CONVERSATIONS_MONTH / 1e6 * PRICE_PER_M
    rag   = RAG_TOKENS_PER_CALL * CONVERSATIONS_MONTH / 1e6 * PRICE_PER_M
    print(f"stuffing: {stuff:,.0f} EUR/month   RAG: {rag:,.0f} EUR/month   ratio: {stuff / max(rag, 1e-9):,.0f}x")
    check("ARTICLES * tokens fits in 128k (otherwise stuffing is impossible)", per_article * ARTICLES < 128_000,
          "this is the 'does not fit' row of the table; raise ARTICLES to see it break")
else:
    check("fill ARTICLES, CONVERSATIONS_MONTH and PRICE_PER_M", False)'''),
    (C, '''DECISION = "TODO: which would you choose for a shop with YOUR numbers, and what is the break-even? (3 sentences)"
check("wrote a decision", not DECISION.startswith("TODO"))
score()'''),
]
