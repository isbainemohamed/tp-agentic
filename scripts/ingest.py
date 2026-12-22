"""Upload documents (.md .txt .pdf), index them, and use the index right away.

UPLOAD + INDEX
    python scripts/ingest.py                       # built-in NovaShop help center
    python scripts/ingest.py data/shop/docs        # the generated NovaShop documents
    python scripts/ingest.py my_docs/ --append     # add/replace these files, keep the rest of the index
    python scripts/ingest.py my_docs/ --store weaviate --size 600 --overlap 80

USE IT (no re-upload)
    python scripts/ingest.py --ask "How long does the smart watch battery last?"
    python scripts/ingest.py --chat                # talk to the RAG assistant (cites sources)
    python scripts/ingest.py --stats               # how many chunks are stored?

Store and embeddings come from .env: VECTOR_STORE=weaviate | azure_search (persistent), EMBEDDING_MODEL or
AZURE_OPENAI_EMBEDDING_DEPLOYMENT. IMPORTANT: use the SAME embedder for upload and for questions.
With VECTOR_STORE=memory nothing survives the script, so upload + --ask/--chat happen in ONE run.
After uploading, set INDEX_REUSE=1 in .env: notebooks and the MCP server then use the stored index without re-uploading.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import os  # noqa: E402

from agentic.rag import build_chunks, get_embedder, load_documents, rag_answer  # noqa: E402
from agentic.vectorstores import connect_index, make_vector_index  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("folder", nargs="?", help="folder with .md/.txt/.pdf files to upload (omit to only query the existing index)")
ap.add_argument("--store", help="memory | weaviate | azure_search (default: $VECTOR_STORE)")
ap.add_argument("--append", action="store_true", help="keep the existing index; replace only the uploaded files")
ap.add_argument("--size", type=int, default=450, help="chunk size in characters (long PDFs: 1200)")
ap.add_argument("--overlap", type=int, default=60)
ap.add_argument("--ask", help="run one question against the index")
ap.add_argument("--chat", action="store_true", help="interactive question answering with citations")
ap.add_argument("--stats", action="store_true", help="show how many chunks the index holds")
ap.add_argument("--default-kb", action="store_true", help="upload the built-in NovaShop help center")
a = ap.parse_args()

if a.default_kb:
    a.folder = str(ROOT / "data" / "shop" / "kb")
if not (a.folder or a.ask or a.chat or a.stats):
    ap.print_help()
    sys.exit(0)

embedder = get_embedder()
print("embedder:", type(embedder).__name__, getattr(embedder, "model", ""))
if type(embedder).__name__ == "HashingEmbedder":
    print("  (offline hashing embedder: works, but is NOT semantic. For real search set EMBEDDING_MODEL or an Azure embedding deployment.)")

# ---------------------------------------------------------------- 1. upload + index
index = None
if a.folder:
    docs = load_documents(a.folder)
    if not docs:
        sys.exit(f"No .md/.txt/.pdf files with text found in {a.folder}")
    chunks = build_chunks(docs, size=a.size, overlap=a.overlap)
    print(f"\n{len(docs)} documents -> {len(chunks)} chunks")
    for name, text in docs:
        print(f"  {name:34} {len(text):>7} chars")
    index = make_vector_index(chunks, embedder, a.store, reset=not a.append)
    print(f"\nindexed in: {index.name}" + ("  (appended)" if a.append else ""))
    if index.name == "hybrid":
        print("  memory store: this index disappears when the script ends. Use --ask/--chat now, or set VECTOR_STORE=weaviate|azure_search.")

# ---------------------------------------------------------------- 2. use it
if index is None and (a.ask or a.chat or a.stats):
    index = connect_index(embedder, a.store)       # already uploaded: no re-embedding of documents
    print(f"connected to existing {index.name} index")

if a.stats:
    print(index.stats() if hasattr(index, "stats") else "stats not available for this store")


def answer(question: str) -> None:
    for c, s in index.search(question, k=3):
        print(f"  [{s:.3f}] {c.id:30} {c.text[:90]!r}")
    if os.getenv("LLM_MODEL") or any(os.getenv(k) for k in ("AZURE_OPENAI_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY",
                                                             "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GITHUB_TOKEN")):
        from agentic.notebook import setup
        global _llm
        try:
            _llm
        except NameError:
            _llm = setup()
        out = rag_answer(_llm, index, question)
        print("\nANSWER:", out["answer"], "\nSOURCES:", out["sources"], "\n")
    else:
        print("\n(no LLM key in .env: showing retrieved passages only)\n")


if a.ask:
    answer(a.ask)
if a.chat:
    print("\nAsk about your documents (empty line to quit).")
    while True:
        q = input("you> ").strip()
        if not q:
            break
        answer(q)
