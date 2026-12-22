"""A real MCP server (official SDK, stdio transport) for the TP.

Exposes the three MCP primitives:
  * tools      - functions the model can call
  * resources  - read-only data the client can load
  * prompts    - reusable prompt templates

Run standalone:   python mcp_servers/course_server.py
Inspect it:       npx @modelcontextprotocol/inspector python mcp_servers/course_server.py
"""
import ast
import operator as op
import sqlite3
from pathlib import Path

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
mcp = FastMCP("course-server")


# ------------------------------------------------------------------ tools
@mcp.tool()
def calculate(expression: str) -> str:
    """Safely evaluate an arithmetic expression like '(2+3)*4'."""
    ops = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
           ast.Pow: op.pow, ast.USub: op.neg}

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.operand))
        raise ValueError("unsupported expression")

    return str(ev(ast.parse(expression, mode="eval").body))


@mcp.tool()
def list_students() -> list[dict]:
    """List all students with id, name and track."""
    return _query("SELECT id, name, track FROM students ORDER BY id")


@mcp.tool()
def student_grades(name: str) -> list[dict]:
    """Get the grades of one student by (partial) name."""
    return _query(
        "SELECT s.name, g.course, g.grade FROM grades g JOIN students s ON s.id = g.student_id "
        "WHERE s.name LIKE ? ORDER BY g.course", (f"%{name}%",))


@mcp.tool()
def course_average(course: str) -> dict:
    """Average grade for a course (e.g. 'Machine Learning')."""
    rows = _query("SELECT AVG(grade) AS avg, COUNT(*) AS n FROM grades WHERE course LIKE ?", (f"%{course}%",))
    return rows[0]


@mcp.tool()
def read_note(filename: str) -> str:
    """Read a markdown note from the data/knowledge_base folder (path traversal is blocked)."""
    kb = (DATA / "knowledge_base").resolve()
    p = (kb / filename).resolve()
    if kb not in p.parents or not p.exists():
        return f"ERROR: '{filename}' not found in knowledge base."
    return p.read_text(encoding="utf-8")


# ------------------------------------------------------------------ resources
@mcp.resource("kb://index")
def kb_index() -> str:
    """List of knowledge-base files."""
    return "\n".join(sorted(p.name for p in (DATA / "knowledge_base").glob("*.md")))


@mcp.resource("kb://note/{filename}")
def kb_note(filename: str) -> str:
    """One knowledge-base note."""
    return read_note(filename)


# ------------------------------------------------------------------ prompts
@mcp.prompt()
def explain_concept(concept: str, level: str = "beginner") -> str:
    """Prompt template: explain an AI concept at a given level."""
    return f"Explain '{concept}' to a {level} student in under 120 words, with one concrete example."


# ------------------------------------------------------------------ helpers
def _db() -> sqlite3.Connection:
    """In-memory DB seeded from data/students.sql (read-only demo data)."""
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript((DATA / "students.sql").read_text(encoding="utf-8"))
    return con


def _query(sql: str, params: tuple = ()) -> list[dict]:
    con = _db()
    try:
        return [dict(r) for r in con.execute(sql, params).fetchall()]
    finally:
        con.close()


if __name__ == "__main__":
    mcp.run()  # stdio
