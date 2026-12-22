"""Hermetic tests: no real .env, no network, no Azure. Runs before any test module imports `agentic`."""
import os

os.environ["NOVASHOP_NO_DOTENV"] = "1"          # agentic.llm and the MCP servers skip loading the project .env

import pytest  # noqa: E402

# settings that change behaviour; a developer's shell may have them set
_RESET = ["LLM_MODEL", "EMBEDDING_MODEL", "VECTOR_STORE", "KB_DIR", "INDEX_REUSE", "SHOP_DB",
          "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_EMBEDDING_DEPLOYMENT",
          "AZURE_OPENAI_EMBEDDING_ENDPOINT", "AZURE_OPENAI_EMBEDDING_KEY", "AZURE_OPENAI_BASE_URL",
          "AZURE_SEARCH_ENDPOINT", "AZURE_SEARCH_KEY", "AZURE_SEARCH_INDEX"]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in _RESET:
        monkeypatch.delenv(k, raising=False)
