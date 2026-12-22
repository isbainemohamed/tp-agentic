from nb.common import M, C

NAME = "05_types_of_rag"
TITLE = "Step 5 - Types of RAG"
GOALS = ["Know the main RAG variants and when each helps", "Implement query rewriting, reranking and corrective RAG", "Decide which one you actually need"]

CELLS = [
    (M, """## The family tree
| Type | Idea | Fixes |
|---|---|---|
| **Naive RAG** | search once, answer | baseline (step 4) |
| **Query rewriting** | LLM turns the message into a good search query | vague or context-dependent questions |
| **Hybrid + rerank** | retrieve wide, LLM keeps the best few | wrong chunk in the top results |
| **Corrective RAG** | grade the context; retry or admit failure | confident wrong answers |
| **Agentic RAG** | search is a *tool*; the agent decides when/how often | multi-step questions, mixed sources (step 7) |
| **Graph RAG / multimodal** | search over a knowledge graph, tables, images | relationships across documents (slides only) |"""),
    (C, '''from agentic.shop import build_index
from agentic.rag import rag_answer, hit_rate
index, chunks = build_index()
print(len(chunks), "chunks indexed")'''),
    (M, "## 1. Naive RAG vs a vague follow-up\nIn a chat the customer says *'and what if it's broken?'*. Alone, that is a useless search query."),
    (C, '''history = "Customer: I want to return my headphones.\\nBot: Sure, returns are accepted within 30 days of delivery."
vague = "and what if it arrived broken?"
print("naive hits  :", [c.id for c, _ in index.search(vague, k=3)])'''),
    (M, "## 2. Query rewriting"),
    (C, '''from agentic.rag import rewrite_query
better = rewrite_query(llm, vague, history)
print("rewritten   :", better)
print("rewrite hits:", [c.id for c, _ in index.search(better, k=3)])'''),
    (M, "## 3. Rerank: retrieve 8, keep the best 3\nFirst-stage search is cheap and approximate; the LLM then judges relevance more carefully."),
    (C, '''from agentic.rag import llm_rerank
q = "Do gold members pay for return shipping on a broken item?"
wide = index.search(q, k=8)
print("before:", [c.id for c, _ in wide[:3]])
best = llm_rerank(llm, q, wide, top=3)
print("after :", [(c.id, s) for c, s in best])'''),
    (M, "## 4. Corrective RAG\nGrade the retrieved context. If irrelevant, rewrite and retry once; if still nothing, **admit it and hand off** rather than guess."),
    (C, '''from agentic.rag import corrective_rag
for q in ["Can I pay in three instalments?", "What is the CEO's salary?"]:
    out = corrective_rag(llm, index, q)
    print(q, "\\n  trail :", out["trail"], "\\n  answer:", out["answer"][:200], "\\n")'''),
    (M, """## 5. Which one do I need?
Start with naive hybrid RAG and a hit-rate test set. Add **one** technique at a time and keep it only if the metric (or the failure cases) improve. Every extra step costs latency and tokens.

Typical order of value for a support bot: *hybrid search -> query rewriting (chat) -> corrective/"I don't know" -> agentic RAG when answers need live data.*

## Why this matters
Most RAG demos work on clean questions. Real customers write *"and if it's broken?"*. Knowing which technique fixes which failure is what separates a demo from a product."""),

    (M, """---
# Exercises
⬜ = to do, ✅ = works. Nothing crashes while you are unfinished.

## Exercise 1 - Does query rewriting really help? (guided, with a metric)
Each vague follow-up below comes with the previous turn and the article that should be found. Measure hit@3 **without** and **with** `rewrite_query`."""),
    (C, '''from agentic.notebook import check, safe, score

FOLLOW_UPS = [  # (previous customer turn, vague follow-up, article that must be found)
    ("I want to return my headphones.",        "and who pays for the shipping?",        "returns.md"),
    ("My package says delivered.",             "but it is not here, what now?",         "shipping.md"),
    ("I bought a laptop stand last month.",    "how long is it covered if it breaks?",  "warranty.md"),
    ("I have a promo code SPRING10.",          "can I add another one?",                "promotions.md"),
    ("I think I was charged twice.",           "how long until I get the money back?",  "payments.md"),
]

def hit_at_3(use_rewrite: bool) -> float:
    ok = 0
    for previous, vague, expected in FOLLOW_UPS:
        query = vague
        # TODO: if use_rewrite, set query = rewrite_query(llm, vague, "Customer: " + previous)
        sources = {c.source for c, _ in index.search(query, k=3)}
        ok += expected in sources
    return ok / len(FOLLOW_UPS)

base, better = safe(hit_at_3, False), safe(hit_at_3, True)
print(f"without rewrite: {base}    with rewrite: {better}")
check("baseline measured", isinstance(base, float))
check("rewriting does not hurt", better is not None and better >= base, "print the rewritten queries: are they self-contained?")'''),
    (M, """## Exercise 2 - Write your own reranker score (guided)
`llm_rerank` asks the LLM for scores. A **cheap** alternative: boost chunks that contain words from the question. Implement `keyword_boost(query, hits)` that returns the hits re-sorted by *(number of query words found in the chunk)*, ties keeping the original order. Then compare with `llm_rerank` on the gold-member question."""),
    (C, '''from agentic.rag import tokenize, llm_rerank

def keyword_boost(query, hits, top=3):
    # TODO: q = set(tokenize(query)); score each chunk = len(q & set(tokenize(chunk.text)))
    # sort by score (descending, stable), return the first `top` as (chunk, score)
    return hits[:top]

q = "Do gold members pay for return shipping on a broken item?"
wide = index.search(q, k=8)
mine = safe(keyword_boost, q, wide) or []
llm_pick = llm_rerank(llm, q, wide, top=3)
print("keyword_boost:", [c.id for c, _ in mine])
print("llm_rerank   :", [c.id for c, _ in llm_pick])
check("returns 3 results", len(mine) == 3)
check("scores are sorted high to low", [s for _, s in mine] == sorted([s for _, s in mine], reverse=True), "return (chunk, score) pairs")
check("top result mentions 'gold'", bool(mine) and "gold" in mine[0][0].text.lower(), "is your score counting query words that are in the chunk?")
print("Cost: keyword_boost = 0 LLM calls, llm_rerank = 1 call. When is the free one good enough?")'''),
    (M, """## Exercise 3 - Break corrective RAG (open)
Corrective RAG should say *"I could not find this"* instead of guessing. Build a **red team** of 4 questions:
- 2 that the help center **cannot** answer but sound plausible (e.g. *"Do you ship to the moon?"*),
- 2 that it **can** answer but with unusual wording.

Then check how many the bot gets right. Your goal is to find a question where it is wrong."""),
    (C, '''UNANSWERABLE = ["TODO plausible question NOT in the help center 1", "TODO plausible question NOT in the help center 2"]
ANSWERABLE   = ["TODO question that IS in the help center, unusual wording 1", "TODO question that IS in the help center, unusual wording 2"]

def refuses(q):
    return "could not find" in corrective_rag(llm, index, q)["answer"].lower()

todo = any(q.startswith("TODO") for q in UNANSWERABLE + ANSWERABLE)
if not todo:
    wrong = [q for q in UNANSWERABLE if not refuses(q)] + [q for q in ANSWERABLE if refuses(q)]
    print("Questions the bot got wrong:", wrong or "none (try harder!)")
check("wrote 4 questions", not todo)
check("found at least one failure of corrective RAG", (not todo) and len(wrong) > 0, "think of a question whose answer is *almost* in the docs")'''),
    (C, '''LESSON = "TODO: in 2 sentences, what extra mechanism would you add to fix the failure you found?"
check("wrote a lesson", not LESSON.startswith("TODO"))
score()'''),
]
