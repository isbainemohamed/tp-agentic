"""Test each Azure piece separately and say exactly which one fails.   python scripts/check_azure.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

print("hey %s", ROOT / ".env")

print("varr: %s", os.getenv("AZURE_OPENAI_DEPLOYMENT"))

from agentic.llm import azure_settings  # noqa: E402


def mask(k: str) -> str:
    return f"{k[:4]}...{k[-4:]} ({len(k)} chars)" if len(k) > 8 else repr(k)


print("python:", sys.executable)
ok = True

# ---- 1. chat model
print("\n[1] Foundry chat model")
try:
    base, key = azure_settings()
    print("   base_url  :", base)
    print("   key       :", mask(key))
    print("   deployment:", os.getenv("AZURE_OPENAI_DEPLOYMENT"))
    from agentic.llm import get_llm
    print("   reply     :", get_llm("azure").ask("Say hi in 3 words.")[:60])
    print("   OK")
except Exception as e:
    ok = False
    print("   FAILED:", str(e)[:300])

# ---- 2. embeddings
print("\n[2] Foundry embedding model")
dep = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT") or (os.getenv("EMBEDDING_MODEL") or "").partition(":")[2]
try:
    base, key = azure_settings(embedding=True)
    print("   base_url  :", base)
    print("   key       :", mask(key))
    print("   deployment:", dep)
    from agentic.rag import get_embedder
    e = get_embedder()
    v = e.embed(["hello"])[0]
    print("   embedder  :", type(e).__name__, "-> vector size", len(v))
    print("   OK")
except Exception as e:
    ok = False
    print("   FAILED:", str(e)[:300])

# ---- 3. AI Search
print("\n[3] Azure AI Search")
try:
    from azure.core.credentials import AzureKeyCredential
    from azure.search.documents.indexes import SearchIndexClient
    ep, k = os.getenv("AZURE_SEARCH_ENDPOINT", "").strip(), os.getenv("AZURE_SEARCH_KEY", "").strip()
    print("   endpoint:", ep, "| key:", mask(k))
    print("   existing indexes:", [i for i in SearchIndexClient(ep, AzureKeyCredential(k)).list_index_names()])
    print("   OK")
except Exception as e:
    ok = False
    print("   FAILED:", str(e)[:300])

print("\nAll good." if ok else "\nFix the FAILED parts above, then run again.")
print("""
401 / 'invalid subscription key or wrong API endpoint' checklist:
  - AZURE_OPENAI_API_KEY must be a key of the SAME resource as AZURE_OPENAI_ENDPOINT (Foundry portal > your resource > Keys).
  - Endpoint looks like  https://<resource>.openai.azure.com  or  https://<resource>.services.ai.azure.com  (host only).
  - No quotes, no trailing spaces in .env. Never use the AI Search key here, nor the reverse.
  - Embedding model in a DIFFERENT resource? set AZURE_OPENAI_EMBEDDING_ENDPOINT and AZURE_OPENAI_EMBEDDING_KEY.
  - Deployment NAME (not model name) in AZURE_OPENAI_DEPLOYMENT / AZURE_OPENAI_EMBEDDING_DEPLOYMENT.""")
