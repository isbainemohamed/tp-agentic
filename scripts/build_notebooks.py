"""Generates notebooks/*.ipynb from scripts/nb/*.py.  Run: python scripts/build_notebooks.py"""
import importlib
import sys
from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT = HERE.parent / "notebooks"
OUT.mkdir(exist_ok=True)

from nb.common import SETUP  # noqa: E402

MODULES = ["nb01_llm", "nb02_prompting", "nb03_context", "nb04_rag", "nb05_rag_types",
           "nb06_workflows", "nb07_agent", "nb08_mcp", "nb09_multi", "nb10_capstone"]


def build(mod):
    m = importlib.import_module(f"nb.{mod}")
    n = nbf.v4.new_notebook()
    head = f"# {m.TITLE}\n\n**Goals**\n" + "\n".join(f"- {g}" for g in m.GOALS)
    n.cells = [nbf.v4.new_markdown_cell(head), nbf.v4.new_code_cell(SETUP)]
    for kind, src in m.CELLS:
        n.cells.append((nbf.v4.new_markdown_cell if kind == "md" else nbf.v4.new_code_cell)(src.strip("\n")))
    n.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nbf.write(n, OUT / f"{m.NAME}.ipynb")
    print("wrote", m.NAME)


if __name__ == "__main__":
    for mod in MODULES:
        build(mod)
