from nb.common import M, C

NAME = "04_rag_from_scratch"
TITLE = "Step 4 - RAG from scratch"
GOALS = ["Chunk, index, retrieve and generate with citations", "Compare keyword (BM25), vector and hybrid search with a metric", "Make the bot say 'I don't know' instead of inventing"]

CELLS = [
    (M, "## The pipeline\n`documents -> chunks -> index -> retrieve top-k -> prompt with those chunks -> answer`"),
    (M, "## 1. Load and chunk\nChunks are the unit we search. Too small: no context. Too big: noise and cost."),
    (C, '''from agentic.rag import load_documents, build_chunks
docs = load_documents(SHOP_KB)
print([n for n, _ in docs])
chunks = build_chunks(docs, size=450, overlap=60)
print(len(chunks), "chunks. Example:\\n", chunks[5])'''),
    (M, "**Experiment:** rerun with `size=150` and `size=2000`; look at the number of chunks, and at the hit rate in section 3."),
    (M, "## 2. Three ways to search"),
    (C, '''from agentic.rag import BM25Index, VectorIndex, HybridIndex, get_embedder
bm25 = BM25Index(chunks)                     # keywords (exact words, codes, names)
vec  = VectorIndex(chunks, get_embedder())   # meaning (embeddings). Offline fallback if no embedding deployment
hyb  = HybridIndex([bm25, vec])              # both, merged with Reciprocal Rank Fusion
q = "my parcel says delivered but I never got it"
for name, idx in [("bm25", bm25), ("vector", vec), ("hybrid", hyb)]:
    print(f"--- {name}")
    for c, s in idx.search(q, k=3):
        print(f"  {s:.3f} {c.id:14} {c.text[:70]!r}")'''),
    (M, """- **BM25** is great when the customer uses the same words as the article (order codes, product names).
- **Embeddings** match meaning ("parcel" ~ "package"). With the offline hashing embedder this is *not* semantic. For real embeddings set `EMBEDDING_MODEL` in `.env` (free: `ollama:nomic-embed-text` locally, or `gemini:gemini-embedding-001`).
- **Hybrid** is the safe default in production."""),
    (M, """### Same words vs same meaning
Two queries, one article. The first shares words with the help center, the second shares only the *idea*. Watch which retriever survives."""),
    (C, '''same_words = "return window days after delivery"
same_idea  = "can I send the thing back if I changed my mind?"
for label, q in [("same words", same_words), ("same idea ", same_idea)]:
    for name, idx in [("bm25", bm25), ("vector", vec)]:
        top = idx.search(q, k=1)
        print(f"{label} | {name:6} -> {top[0][0].id if top else '(nothing found)'}")
print("\\nWith real embeddings the 'same idea' query is found by `vector` even with no shared words.")'''),
    (M, "## 3. Measure, don't guess: hit rate @ k\nA tiny test set: *question -> the article that must be found*."),
    (C, '''from agentic.rag import hit_rate
QA = [("How long do I have to send an item back?", "returns.md"),
      ("My parcel says delivered but it is not here", "shipping.md"),
      ("I was charged twice", "payments.md"),
      ("Can I change the delivery address?", "account.md"),
      ("How long is the warranty on a laptop stand?", "warranty.md"),
      ("Can I use two promo codes?", "promotions.md"),
      ("Is delivery free for gold members?", "shipping.md"),
      ("battery drains fast on my watch", "warranty.md")]
for name, idx in [("bm25", bm25), ("vector", vec), ("hybrid", hyb)]:
    print(f"{name:7} hit@1={hit_rate(idx, QA, 1):.2f}  hit@3={hit_rate(idx, QA, 3):.2f}")'''),
    (M, "## 4. Generate a grounded answer\nThe prompt says: use ONLY the context, cite sources, otherwise say you don't know."),
    (C, '''from agentic.rag import rag_answer, RAG_PROMPT
print(RAG_PROMPT)
out = rag_answer(llm, hyb, "I'm a gold member and my headphones arrived broken. Do I pay return shipping?")
print("\\n", out["answer"]); print("SOURCES:", out["sources"])'''),
    (M, "## 5. The 'I don't know' test"),
    (C, 'print(rag_answer(llm, hyb, "Do you offer a student discount of 20 percent?")["answer"])'),
    (M, """## 6. A real vector database (Weaviate local, or Azure AI Search)
Our in-memory index is perfect for learning, but a company needs persistence, filters and millions of chunks. Both options below expose the **same `.search(query, k)`**, so the rest of the notebook is unchanged.

| Store | Where | Setup |
|---|---|---|
| **Weaviate** | your laptop, open source | `docker compose up -d` (file `docker-compose.yml` is in the project root), `pip install weaviate-client` |
| **Azure AI Search** | Azure (Free tier available) | create a Search service, set `AZURE_SEARCH_ENDPOINT` + `AZURE_SEARCH_KEY`, `pip install azure-search-documents` |

Pick one with `VECTOR_STORE=weaviate` (or `azure_search`) in `.env`, or directly in code as below. The cell skips itself if the store is not running."""),
    (C, '''from agentic.vectorstores import WeaviateIndex
try:
    wv = WeaviateIndex(chunks, get_embedder())          # embeds every chunk and uploads it
    for c, s in wv.search("my parcel says delivered but I never got it", k=3):
        print(f"  {s:.3f} {c.id:14} {c.text[:70]!r}")
    print("hit@3 on Weaviate:", hit_rate(wv, QA, 3))
    wv.close()
except Exception as e:
    print("Weaviate not available -> skipped.", str(e)[:150])'''),
    (C, '''import os
from agentic.vectorstores import AzureSearchIndex
if os.getenv("AZURE_SEARCH_ENDPOINT"):
    az = AzureSearchIndex(chunks, get_embedder())
    print("hit@3 on Azure AI Search:", hit_rate(az, QA, 3))
else:
    print("AZURE_SEARCH_ENDPOINT not set -> skipped (optional).")'''),
    (M, "> **Tip:** after this, `build_index()` (used by notebooks 5 to 10) picks the same store automatically from `VECTOR_STORE`."),
    (M, """## Where RAG still fails (this drives the next steps)
- *"My order is late, where is it?"* -> the answer is in a **database**, not in documents.
- *"Refund order 1005"* -> RAG can **read**, it cannot **do**.
- *"it broke"* (follow-up with no context) -> the query is too vague to search.
- Wrong chunk retrieved -> confident wrong answer.

## Exercise
Add a 7th article `data/shop/kb/gifts.md` (gift wrapping, gift receipts) and 3 new QA pairs. Does hit@3 stay at 1.0?"""),
]
