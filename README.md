# TP Agentic AI: build a support chatbot, step by step

You build the support assistant of **NovaShop** (a fictional online electronics shop) in 10 notebooks: LLM calls, prompting and structured outputs, context window and cost, RAG, workflows, agents, MCP servers, multi-agent systems, and a final evaluation. Every notebook ends with graded exercises (⬜ to do, ✅ done).

Works on **Windows, macOS and Linux**, in **VS Code**, **JupyterLab**, **GitHub Codespaces** and **Google Colab**. You need **one** LLM API key, and free ones exist.

- [Quick start](#quick-start-5-minutes)
- [Install on Windows](#windows) · [macOS](#macos) · [Linux](#linux)
- [VS Code](#vs-code) · [JupyterLab](#jupyterlab) · [Colab](#google-colab-nothing-to-install) · [Codespaces](#github-codespaces-nothing-to-install)
- [Get an API key (free options)](#get-an-api-key-free-options)
- [Course map](#course-map) · [Optional extras](#optional-extras) · [Troubleshooting](#troubleshooting) · [Project layout](#project-layout) · [For teachers](#for-teachers)

## Quick start (5 minutes)

```bash
git clone https://github.com/YOUR_USER/tp-agentic-ai.git
cd tp-agentic-ai
python scripts/setup.py        # macOS / Linux: python3 scripts/setup.py
```

Then open `.env`, paste ONE API key, and start with `notebooks/01_what_is_an_llm.ipynb`. The installer creates the virtual environment, installs everything, registers the Jupyter kernel `Python (tp-agentic-ai)`, creates your `.env` and runs a health check. Details per system below.

No API key yet? Put `LLM_MODEL=mock` in `.env` to run everything offline with scripted fake answers (good for checking the install, useless for learning).

---

## Windows

1. **Python 3.10 to 3.13**: install from https://www.python.org/downloads/ and tick **"Add python.exe to PATH"** on the first screen. Check in PowerShell: `python --version`.
2. **Git**: https://git-scm.com/download/win (default options are fine). Check: `git --version`.
3. **VS Code** (recommended): https://code.visualstudio.com/
4. Open **PowerShell** (not as administrator) and run:

```powershell
git clone https://github.com/YOUR_USER/tp-agentic-ai.git
cd tp-agentic-ai
python scripts/setup.py
```

5. Activate the environment each time you open a new terminal:

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell says *running scripts is disabled*, run this once and retry: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. In `cmd.exe` use `.venv\Scripts\activate.bat` instead.

6. Start Jupyter: `jupyter lab`, or open the folder in VS Code (below).

**No Git?** Click **Code > Download ZIP** on GitHub, unzip, open PowerShell in the folder, run `python scripts/setup.py`.

**Optional:** Docker Desktop (local Weaviate), Node.js LTS (third-party MCP servers in notebook 8), Ollama (free local models).

## macOS

1. **Python 3.10 to 3.13**: `brew install python@3.12` (Homebrew from https://brew.sh), or the installer from python.org. Check: `python3 --version`.
2. **Git**: `git --version` (macOS offers to install the Xcode command line tools the first time).
3. Run:

```bash
git clone https://github.com/YOUR_USER/tp-agentic-ai.git
cd tp-agentic-ai
python3 scripts/setup.py
source .venv/bin/activate        # every new terminal
jupyter lab
```

## Linux

Debian / Ubuntu need two extra packages for virtual environments:

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip git
git clone https://github.com/YOUR_USER/tp-agentic-ai.git
cd tp-agentic-ai
python3 scripts/setup.py
source .venv/bin/activate        # every new terminal
jupyter lab
```

Fedora: `sudo dnf install python3 git`. Arch: `sudo pacman -S python git`.

---

## VS Code

1. Install **VS Code**, then the extensions **Python** and **Jupyter** (the project recommends them: VS Code shows a prompt when you open the folder).
2. `File > Open Folder...` and choose `tp-agentic-ai`.
3. Open a notebook from the `notebooks/` folder.
4. Top right, click **Select Kernel > Python Environments** and choose **Python (tp-agentic-ai)** or the one named `.venv`.
5. Run cells with **Shift+Enter**. Open a terminal with ``Ctrl+` `` (it activates `.venv` automatically).

The notebooks find the project root by themselves, so they work whether VS Code starts them from the project folder or from `notebooks/`.

## JupyterLab

```bash
# after activating .venv
jupyter lab
```

Open `notebooks/01_what_is_an_llm.ipynb`. When asked for a kernel, choose **Python (tp-agentic-ai)**.

## Google Colab (nothing to install)

1. Open a notebook: `https://colab.research.google.com/github/YOUR_USER/tp-agentic-ai/blob/main/notebooks/01_what_is_an_llm.ipynb`
2. Click the key icon (**Secrets**), add a secret named after your provider (`OPENROUTER_API_KEY`, `GEMINI_API_KEY`...), paste the key, switch **Notebook access** on.
3. Run the first code cell. It clones this repo, installs the packages and prints `LLM ready -> ...`.
4. Colab forgets your work when it disconnects: use **File > Save a copy in Drive**.

Colab has no Docker and no Ollama, so use a hosted free provider there. The in-memory vector store works as is.

## GitHub Codespaces (nothing to install)

On the repository page: **Code > Codespaces > Create codespace on main**. The environment (Python, Node, packages, Jupyter kernel, `.env`) builds itself in a couple of minutes. Put your key in `.env`, open a notebook and choose the kernel **Python (tp-agentic-ai)**.

---

## Get an API key (free options)

One is enough. Paste it in `.env`.

| Provider | Where | In `.env` |
|---|---|---|
| **OpenRouter** (free models) | https://openrouter.ai/keys | `OPENROUTER_API_KEY=...` and `LLM_MODEL=openrouter:meta-llama/llama-3.3-70b-instruct:free` |
| **Google Gemini** | https://aistudio.google.com/apikey | `GEMINI_API_KEY=...` |
| **Groq** | https://console.groq.com/keys | `GROQ_API_KEY=...` |
| **GitHub Models** | https://github.com/settings/tokens | `GITHUB_TOKEN=...` |
| **Ollama** (offline, on your computer) | https://ollama.com/download then `ollama pull qwen2.5:7b` | `LLM_MODEL=ollama:qwen2.5:7b` |
| **Azure AI Foundry** (paid, if your school gives credits) | Foundry portal | `LLM_MODEL=azure`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` (+ `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` for semantic search) |

Free tiers rate-limit. Chain several and the project tries each in turn: `LLM_MODEL=groq,openrouter:meta-llama/llama-3.3-70b-instruct:free,gemini`.

**Never commit `.env` or paste a key into a notebook.** `.env` is already in `.gitignore`. If a key leaks, revoke it in the provider's console and create a new one.

Check everything at any time:

```bash
python scripts/doctor.py          # tells you exactly what is missing
```

---

## Course map

| # | Notebook | You learn |
|---|---|---|
| 0 | `00_setup_colab` | keys and providers (Colab quick check) |
| 1 | `01_what_is_an_llm` | messages, tokens, context window, usage and price |
| 2 | `02_prompting` | zero/one/few-shot, chain of thought, XML tags, Pydantic outputs, injection |
| 3 | `03_context_window` | history, cost, why RAG |
| 4 | `04_rag_from_scratch` | chunks, BM25, vectors, hit rate, vector databases |
| 5 | `05_types_of_rag` | rewriting, reranking, corrective RAG |
| 6 | `06_llm_workflows` | chain, route, parallel, evaluator |
| 7 | `07_tools_and_agent` | tools, the agent loop, guardrails in code |
| 8 | `08_mcp` | MCP servers (customer and admin), audit log |
| 9 | `09_multi_agent` | supervisor, handoff, cost of multi-agent |
| 10 | `10_capstone_compare_and_evaluate` | evaluate three architectures and decide |

## Optional extras

| Feature | How |
|---|---|
| Exact token counts, Claude, Weaviate, Azure AI Search packages | `python scripts/setup.py --extras` |
| Your own documents (.md, .txt, .pdf) | `python scripts/ingest.py data/shop/docs` then `--ask "..."` or `--chat` (see `data/shop/DOCS_GUIDE.md`) |
| Use those documents in every notebook | `KB_DIR=data/shop/docs` in `.env`, restart the kernel |
| Local vector database | install Docker, `docker compose up -d`, `VECTOR_STORE=weaviate` |
| Azure AI Search | `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_KEY`, `VECTOR_STORE=azure_search` |
| Free real embeddings | `ollama pull nomic-embed-text` and `EMBEDDING_MODEL=ollama:nomic-embed-text` |
| MCP servers in Claude Desktop / Cursor | `mcp_servers/README.md` |
| Test Azure (chat, embeddings, search) | `python scripts/check_azure.py` |

Run scripts with the `.venv` active (or call `.venv/bin/python` on macOS/Linux, `.venv\Scripts\python.exe` on Windows).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `python` is not found | macOS/Linux: use `python3`. Windows: reinstall Python with *Add to PATH* ticked, or use `py scripts/setup.py`. |
| `ModuleNotFoundError: No module named ...` | You are not using the project's Python. Activate `.venv`, or select the `Python (tp-agentic-ai)` kernel. Run `python scripts/doctor.py`. |
| `No module named 'mcp.server.fastmcp'` | mcp 2.x got installed. Run `python -m pip install "mcp>=1.8,<2"`. |
| `python3 -m venv` fails on Ubuntu | `sudo apt install python3-venv`. |
| PowerShell: *running scripts is disabled* | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or use `cmd.exe` and `.venv\Scripts\activate.bat`. |
| The notebook still shows old settings | Restart the kernel after editing `.env` or any file in `agentic/`. |
| `401` or *invalid subscription key* (Azure) | Key and endpoint must belong to the same resource. Run `python scripts/check_azure.py`. |
| `429` / rate limit on a free tier | Wait a minute, or chain providers in `LLM_MODEL` (see above). |
| `[Blocked by Azure's content filter...]` | Azure refused the prompt (normal for the injection examples in notebook 2). |
| A package has no wheel on a very new Python | Use Python 3.12 or 3.13: `python3.12 scripts/setup.py --recreate`. |
| Exercise checks show ⬜ | Normal: they turn ✅ as you fill in the `TODO`s. |
| Windows: garbled characters in the terminal | Run `chcp 65001` or use VS Code's terminal; the notebooks are not affected. |

## Project layout

```
agentic/            the small framework you use (llm, rag, tools, agent, mcp_bridge, parsing, pricing...)
notebooks/          the 11 notebooks (generated, do not edit by hand)
scripts/nb/         the notebook sources: edit these, then run scripts/build_notebooks.py
scripts/            setup.py, doctor.py, ingest.py, check_azure.py, check_mcp.py, run_notebooks.py, parse_outputs.py
mcp_servers/        customer and admin MCP servers
data/shop/          the NovaShop database (shop.sql), help center (kb/) and extra documents (docs/)
tests/              pytest suite (offline, no API key)
templates/          VS Code and Codespaces settings, copied into place by setup.py
.github/workflows/  CI on Windows, macOS and Linux
```

## For teachers

1. Replace `YOUR_USER` in this README and in `scripts/nb/common.py` (`REPO_URL`) with your GitHub name, then `python scripts/build_notebooks.py` and commit. The repository must be **public** for the Colab clone to work without a login.
2. Before class: `python -m pytest tests -q`, `python scripts/run_notebooks.py mock`, `python scripts/check_mcp.py`. CI runs the same on three operating systems for every push.
3. `python scripts/run_notebooks.py azure` (or any provider) runs every notebook against a real model; some checks only pass with a real model.
4. Notebooks are generated from `scripts/nb/*.py`: edit those, never the `.ipynb` files.
5. Students share nothing: each needs their own `.env`. A single shared key hits rate limits immediately.

## License

Course material. Add the license of your choice (for example MIT) as `LICENSE` before publishing.
