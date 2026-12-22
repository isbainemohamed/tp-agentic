"""One-command install for Windows, macOS and Linux.

    python scripts/setup.py              # venv + core packages + Jupyter kernel + .env + health check
    python scripts/setup.py --extras     # also tiktoken, anthropic, weaviate-client, azure-search-documents
    python scripts/setup.py --recreate   # delete .venv and start again

Use `python3` instead of `python` on macOS / Linux if `python` is not found. Needs Python 3.10 or newer.
Uses only the standard library, so it runs before anything is installed.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
VPY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(cmd: list, **kw) -> None:
    print("  $", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True, cwd=ROOT, **kw)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--extras", action="store_true", help="install optional packages too")
    ap.add_argument("--recreate", action="store_true", help="delete .venv first")
    a = ap.parse_args()

    if sys.version_info < (3, 10):
        print(f"Python 3.10+ is required, you are running {sys.version.split()[0]}. Install a newer Python from python.org.")
        return 1
    print(f"Python {sys.version.split()[0]} on {sys.platform}")

    if a.recreate and VENV.exists():
        print("\n[1/5] removing the old .venv")
        shutil.rmtree(VENV)
    if not VPY.exists():
        print("\n[1/5] creating the virtual environment .venv")
        run([sys.executable, "-m", "venv", VENV])
    else:
        print("\n[1/5] .venv already exists (use --recreate to rebuild it)")

    print("\n[2/5] installing the core packages (a few minutes the first time)")
    run([VPY, "-m", "pip", "install", "--upgrade", "pip", "-q"])
    run([VPY, "-m", "pip", "install", "-r", "requirements.txt"])

    if a.extras:
        print("\n[3/5] installing the optional packages one by one (a failure here is not fatal)")
        for line in (ROOT / "requirements-extras.txt").read_text(encoding="utf-8").splitlines():
            pkg = line.split("#")[0].strip()
            if pkg:
                try:
                    run([VPY, "-m", "pip", "install", pkg])
                except subprocess.CalledProcessError:
                    print(f"  ! could not install {pkg} on this Python. The course still works without it.")
    else:
        print("\n[3/5] optional packages skipped (add --extras for tiktoken, weaviate, azure search, anthropic)")

    print("\n[4/5] registering the Jupyter kernel 'Python (tp-agentic-ai)'")
    run([VPY, "-m", "ipykernel", "install", "--user", "--name", "tp-agentic-ai", "--display-name", "Python (tp-agentic-ai)"])

    print("\n[5/5] configuration files")
    env, example = ROOT / ".env", ROOT / ".env.example"
    if not env.exists() and example.exists():
        shutil.copy(example, env)
        print("  created .env from .env.example. Open it and paste ONE API key (free options are listed inside).")
    else:
        print("  .env already exists, left untouched")
    # VS Code settings / recommended extensions / Codespaces config live in templates/ and are copied into place once
    for src, dst in [("templates/vscode", ".vscode"), ("templates/devcontainer", ".devcontainer")]:
        for f in (ROOT / src).glob("*.json") if (ROOT / src).exists() else []:
            target = ROOT / dst / f.name
            if not target.exists():
                target.parent.mkdir(exist_ok=True)
                shutil.copy(f, target)
                print(f"  created {dst}/{f.name}")

    print("\n" + "=" * 70)
    run([VPY, "scripts/doctor.py"])
    activate = r".venv\Scripts\activate" if os.name == "nt" else "source .venv/bin/activate"
    print(f"""
Done. Next:
  1. edit .env and add your API key        (or set LLM_MODEL=mock to try the course offline)
  2. activate the environment:   {activate}
  3. start the notebooks:        jupyter lab        (or open the folder in VS Code, kernel: Python (tp-agentic-ai))
""")
    return 0


if __name__ == "__main__":
    sys.exit(main())
