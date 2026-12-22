M, C = "md", "code"

# TODO (teacher): put your public GitHub repo here, e.g. https://github.com/<you>/tp-agentic-ai.git
REPO_URL = "https://github.com/YOUR_USER/tp-agentic-ai.git"

SETUP = f'''import sys, os, subprocess
if "google.colab" in sys.modules:                      # Google Colab: fetch the course code and dependencies once
    if not os.path.exists("/content/tp-agentic-ai"):
        subprocess.run(["git", "clone", "-q", "{REPO_URL}", "/content/tp-agentic-ai"], check=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openai>=1.50", "mcp>=1.8,<2", "python-dotenv"], check=True)
    os.chdir("/content/tp-agentic-ai/notebooks")
sys.path.insert(0, "..")                       # make the `agentic` package importable
from agentic.notebook import setup, SHOP_KB
llm = setup()                                  # reads .env / Colab Secrets: any provider (free ones included). LLM_MODEL=mock = offline'''
