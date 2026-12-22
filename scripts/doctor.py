"""Health check: tells you exactly what is missing.   python scripts/doctor.py      (use the .venv python)

Prints plain ASCII on purpose so it never crashes in a Windows console.
"""
import importlib
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
problems = 0


def line(ok: bool | None, text: str, fix: str = "") -> None:
    global problems
    tag = {True: "[ ok ]", False: "[FAIL]", None: "[ -- ]"}[ok]
    print(f"{tag} {text}" + (f"\n         -> {fix}" if fix and ok is not True else ""))
    if ok is False:
        problems += 1


print("TP Agentic AI - health check\n")
line(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]} ({sys.executable})", "need Python 3.10 or newer")
in_venv = Path(sys.prefix).resolve() == (ROOT / ".venv").resolve()
line(True if in_venv else None, "running inside the project's .venv" if in_venv else
     "not running from .venv (fine in Colab/Codespaces/conda)",
     r"activate it: .venv\Scripts\activate (Windows)  or  source .venv/bin/activate (macOS/Linux)")

print("\nCore packages")
for mod, pip in [("openai", "openai"), ("mcp", "mcp<2"), ("dotenv", "python-dotenv"), ("pydantic", "pydantic"),
                 ("pypdf", "pypdf"), ("nbformat", "nbformat"), ("nbclient", "nbclient"), ("ipykernel", "ipykernel"), ("pytest", "pytest")]:
    try:
        importlib.import_module(mod)
        line(True, mod)
    except ImportError:
        line(False, mod, f"python -m pip install \"{pip}\"   (or: python scripts/setup.py)")
try:
    from mcp.server.fastmcp import FastMCP  # noqa: F401
    line(True, "mcp.server.fastmcp (mcp 1.x)")
except ImportError:
    line(False, "mcp 2.x installed: it renamed FastMCP and breaks the MCP servers", 'python -m pip install "mcp>=1.8,<2"')

print("\nOptional packages")
for mod, why in [("tiktoken", "exact token counts (notebook 1)"), ("anthropic", "Claude provider"),
                 ("weaviate", "local vector DB"), ("azure.search.documents", "Azure AI Search")]:
    try:
        importlib.import_module(mod)
        line(True, f"{mod}  ({why})")
    except ImportError:
        line(None, f"{mod} not installed  ({why})", "python scripts/setup.py --extras")

print("\nConfiguration")
env = ROOT / ".env"
line(env.exists(), ".env file", "copy .env.example to .env and add a key")
if env.exists():
    from dotenv import dotenv_values
    cfg = {k: v for k, v in dotenv_values(env).items() if v and v.strip()}
    keys = [k for k in cfg if k.endswith(("_API_KEY", "_TOKEN")) and k != "AZURE_SEARCH_KEY"]
    model = cfg.get("LLM_MODEL", "")
    has_llm = bool(keys) or model.startswith(("mock", "ollama"))
    line(has_llm, f"an LLM is configured ({model or 'auto-detect'}; keys set: {', '.join(keys) or 'none'})",
         "add ONE key in .env (OPENROUTER_API_KEY, GEMINI_API_KEY, GROQ_API_KEY ... are free) or set LLM_MODEL=mock")
    if model.startswith("azure") or "azure" in model:
        miss = [k for k in ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT") if k not in cfg]
        line(not miss, "Azure settings complete", f"missing in .env: {', '.join(miss)}")
    store = cfg.get("VECTOR_STORE", "memory")
    line(True, f"vector store: {store}")

print("\nTools (only needed for some extras)")
for exe, why in [("git", "clone / update the repo"), ("node", "third-party MCP servers (npx) in notebook 8"),
                 ("docker", "local Weaviate"), ("ollama", "free local LLMs")]:
    line(True if shutil.which(exe) else None, f"{exe}" + ("" if shutil.which(exe) else " not found") + f"  ({why})")

print("\nProject")
for p in ["agentic", "notebooks", "data/shop/kb", "mcp_servers/shop_server.py"]:
    line((ROOT / p).exists(), p)

print("\n" + ("Everything needed is in place." if not problems else f"{problems} problem(s) above. Fix the [FAIL] lines first."))
sys.exit(1 if problems else 0)
