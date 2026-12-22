"""Execute every notebook headlessly (default: LLM_MODEL=mock) to verify the project works.
Usage: python scripts/run_notebooks.py [mock|provider:model]"""
import os, sys
from pathlib import Path
import nbformat
from nbclient import NotebookClient

mode = sys.argv[1] if len(sys.argv) > 1 else "mock"
os.environ["LLM_MODEL"] = mode
if mode == "mock":                      # truly offline and hermetic: ignore .env, built-in help center, in-memory index
    os.environ["NOVASHOP_NO_DOTENV"] = "1"
    for k in ("VECTOR_STORE", "KB_DIR", "EMBEDDING_MODEL", "AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "INDEX_REUSE",
              "AZURE_SEARCH_ENDPOINT", "AZURE_SEARCH_KEY", "SHOP_DB"):
        os.environ[k] = ""               # empty beats .env: notebook setup() does not override existing variables
    os.environ["VECTOR_STORE"] = "memory"
print(f"Running notebooks with LLM_MODEL={mode}")
nbdir = Path(__file__).resolve().parent.parent / "notebooks"
failed = 0
for p in sorted(nbdir.glob("*.ipynb")):
    if p.name.startswith("00_"):
        continue   # Colab-only bootstrap (uses ! shell magics and google.colab)
    nb = nbformat.read(p, as_version=4)
    try:
        NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(nbdir)}}).execute()
        print("OK  ", p.name)
    except Exception as e:
        failed += 1
        print("FAIL", p.name, "\n   ", str(e)[-700:])
sys.exit(failed)
