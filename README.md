# TP Agentic AI: build a support chatbot, step by step

You build the support bot of **NovaShop** (an online electronics shop) in 10 notebooks: LLM calls, prompting, context window, RAG, workflows, agents, MCP, multi-agent systems, and a final evaluation. Every notebook ends with graded exercises (⬜ to do, ✅ done).

Pick ONE way to run it.

## Option A: Google Colab (nothing to install, recommended for class)

1. Open a notebook with the badge (teacher: replace `YOUR_USER` once):
   `https://colab.research.google.com/github/YOUR_USER/tp-agentic-ai/blob/main/notebooks/01_what_is_an_llm.ipynb`
2. Add your free API key: click the key icon (**Secrets**) -> *Add new secret* -> name `OPENROUTER_API_KEY` (or `GEMINI_API_KEY`, `GROQ_API_KEY`) -> paste the key -> switch **Notebook access** on.
3. Run the first code cell. It clones this repo, installs the dependencies, and prints `LLM ready -> ...`.
4. Do the notebooks in order. Your answers are lost when Colab disconnects: use *File > Save a copy in Drive*.

No key yet? Add a secret `LLM_MODEL` with value `mock` to run everything offline (answers are fake, you only check that the code runs).

## Option B: your laptop

```bash
git clone https://github.com/YOUR_USER/tp-agentic-ai.git
cd tp-agentic-ai
bash scripts/install_local.sh        # Windows: use WSL, or see "manual install" below
nano .env                            # paste ONE key (free options are listed inside)
source .venv/bin/activate
jupyter lab                          # open notebooks/01_what_is_an_llm.ipynb, kernel: "Python (tp-agentic-ai)"
```

Or open the folder in **VS Code** (Python + Jupyter extensions) and pick the `.venv` kernel.

Manual install (Windows PowerShell):

```powershell
python -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
jupyter lab
```

No download? Teacher can share a zip of the repo (without `.venv`): unzip, then follow Option B from `bash scripts/install_local.sh`.

## Free API keys (one is enough)

| Provider | Key | In `.env` |
|---|---|---|
| OpenRouter (free models) | https://openrouter.ai/keys | `OPENROUTER_API_KEY=...` and `LLM_MODEL=openrouter:meta-llama/llama-3.3-70b-instruct:free` |
| Google Gemini | https://aistudio.google.com/apikey | `GEMINI_API_KEY=...` |
| Groq | https://console.groq.com/keys | `GROQ_API_KEY=...` |
| GitHub Models | https://github.com/settings/tokens | `GITHUB_TOKEN=...` |
| Ollama (offline, local) | https://ollama.com/download then `ollama pull qwen2.5:7b` | `LLM_MODEL=ollama:qwen2.5:7b` |

Free tiers rate-limit. Chain several: `LLM_MODEL=groq,openrouter:meta-llama/llama-3.3-70b-instruct:free,gemini`.
**Never commit `.env` or paste a key in a notebook.**

## Optional extras

| Feature | How |
|---|---|
| Local vector database (Weaviate) | install Docker, `docker compose up -d`, set `VECTOR_STORE=weaviate` |
| Azure AI Search | set `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_KEY`, `VECTOR_STORE=azure_search` |
| MCP server on your machine | `.venv/bin/python scripts/check_mcp.py`, see `mcp_servers/README.md` |

## Course map

| # | Notebook | You learn |
|---|---|---|
| 0 | `00_setup_colab` | keys and providers |
| 1 | `01_what_is_an_llm` | messages, tokens, hallucinations |
| 2 | `02_prompting` | role, few-shot, JSON, injection |
| 3 | `03_context_window` | history, cost, why RAG |
| 4 | `04_rag_from_scratch` | chunks, BM25, vectors, Weaviate |
| 5 | `05_types_of_rag` | rewrite, rerank, corrective |
| 6 | `06_llm_workflows` | chain, route, parallel |
| 7 | `07_tools_and_agent` | tools, agent loop, guardrails |
| 8 | `08_mcp` | MCP server and clients |
| 9 | `09_multi_agent` | supervisor, handoff, cost |
| 10 | `10_capstone_compare_and_evaluate` | evaluate and decide |

## Teacher notes

- Notebooks are generated: edit `scripts/nb/*.py`, then `python scripts/build_notebooks.py`.
- Before class: `python -m pytest tests/ -q` and `python scripts/run_notebooks.py mock`.
- Set `REPO_URL` in `scripts/nb/common.py`, rebuild, and push, so the Colab cell can clone the repo.
- The repo must be **public** for the Colab clone to work without a login.
- `.gitignore` must contain `.env`, `.venv/` and `node_modules/` (check before the first push).
