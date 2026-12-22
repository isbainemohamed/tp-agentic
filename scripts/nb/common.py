M, C = "md", "code"

# TODO (teacher): put your public GitHub repo here, e.g. https://github.com/<you>/tp-agentic-ai.git
REPO_URL = "https://github.com/YOUR_USER/tp-agentic-ai.git"

# Works wherever the notebook is started from: JupyterLab (cwd = notebooks/), VS Code (cwd = project root or notebooks/),
# Codespaces, Colab (clones the repo first). It finds the project root by looking for the `agentic` folder.
SETUP = f'''import sys, os, subprocess
from pathlib import Path
if "google.colab" in sys.modules:                      # Google Colab: fetch the course code and dependencies once
    if not os.path.exists("/content/tp-agentic-ai"):
        subprocess.run(["git", "clone", "-q", "{REPO_URL}", "/content/tp-agentic-ai"], check=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openai>=1.50", "mcp>=1.8,<2", "python-dotenv", "pydantic", "pypdf"], check=True)
    os.chdir("/content/tp-agentic-ai/notebooks")
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "agentic").is_dir())   # project root, wherever we start
sys.path.insert(0, str(ROOT))                      # make the `agentic` package importable
from agentic.notebook import setup, SHOP_KB
llm = setup()                                      # reads .env / Colab Secrets: any provider (free ones included). LLM_MODEL=mock = offline'''
