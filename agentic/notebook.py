"""One-liner setup used by every notebook."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
KB = DATA / "knowledge_base"
SHOP_KB = DATA / "shop" / "kb"
SHOP_MCP_SERVER = ROOT / "mcp_servers" / "shop_server.py"
ADMIN_MCP_SERVER = ROOT / "mcp_servers" / "admin_server.py"


KEYS = ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT",
        "AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY",
        "OPENROUTER_API_KEY", "MISTRAL_API_KEY", "TOGETHER_API_KEY", "GITHUB_TOKEN", "CEREBRAS_API_KEY",
        "LLM_MODEL", "EMBEDDING_MODEL", "VECTOR_STORE", "AZURE_SEARCH_ENDPOINT", "AZURE_SEARCH_KEY", "AZURE_SEARCH_INDEX"]


def load_colab_secrets() -> list[str]:
    """On Google Colab, copy keys from the Secrets panel (key icon) into os.environ."""
    try:
        from google.colab import userdata
    except ImportError:
        return []
    found = []
    for k in KEYS:
        try:
            v = userdata.get(k)
        except Exception:  # missing secret or notebook access not granted
            continue
        if v and not os.getenv(k):
            os.environ[k] = v
            found.append(k)
    return found


def setup(spec: str | None = None):
    """Load .env / Colab secrets, build the LLM, print which provider is used. Returns the LLM."""
    load_colab_secrets()
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    from .llm import get_llm
    llm = get_llm(spec)
    print(f"LLM ready -> {llm.spec}" + ("   (dry-run mode: scripted fake answers)" if llm.spec.startswith("mock") else ""))
    return llm


_RESULTS: dict[str, bool] = {}


def check(label: str, ok, hint: str = "") -> bool:
    """Self-check for exercises. Never raises: an unfinished exercise shows a hint instead of a traceback.

        check("trim keeps the last message", my_fn(...) == expected, "did you slice from the end?")
    """
    ok = bool(ok)
    _RESULTS[label] = ok
    print(("✅ " if ok else "⬜ ") + label + ("" if ok else (f"\n     hint: {hint}" if hint else "")))
    return ok


def safe(fn, *args, **kw):
    """Call a student function; return None (instead of crashing the notebook) if it is still a placeholder or fails."""
    try:
        return fn(*args, **kw)
    except Exception as e:  # noqa: BLE001
        print(f"     (your code raised {type(e).__name__}: {str(e)[:80]})")
        return None


def score() -> None:
    """Print how many self-checks of this notebook pass."""
    done = sum(_RESULTS.values())
    print(f"\nScore: {done}/{len(_RESULTS)} checks passed" + ("  - well done!" if _RESULTS and done == len(_RESULTS) else ""))


def approx_tokens(text: str) -> int:
    """Rough token estimate (about 4 characters per token in English). Good enough to reason about cost."""
    return max(1, len(text) // 4)
