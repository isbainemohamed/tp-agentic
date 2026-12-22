#!/usr/bin/env bash
# One-shot local install:  bash scripts/install_local.sh
# Creates .venv, installs deps, registers the Jupyter kernel, copies .env, checks Docker/Node/Ollama.
set -e
cd "$(dirname "$0")/.."

PY=${PYTHON:-python3}
$PY -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt
python -m ipykernel install --user --name tp-agentic-ai --display-name "Python (tp-agentic-ai)"

[ -f .env ] || { cp .env.example .env; echo "Created .env  -> add ONE API key (free options inside)."; }

echo; echo "Optional tools:"
command -v docker >/dev/null && echo "  docker  OK   -> 'docker compose up -d' starts Weaviate" || echo "  docker  missing (only needed for Weaviate; VECTOR_STORE=memory works without)"
command -v node   >/dev/null && echo "  node    OK   -> third-party MCP servers (npx) available" || echo "  node    missing (only needed for the npx MCP servers in notebook 08)"
command -v ollama >/dev/null && echo "  ollama  OK   -> free local models: ollama pull qwen2.5:7b" || echo "  ollama  missing (https://ollama.com/download, free local LLMs)"

echo; echo "Test the MCP server from the terminal:"
echo "  .venv/bin/python scripts/check_mcp.py"
echo "Start Jupyter:  source .venv/bin/activate && jupyter lab"
