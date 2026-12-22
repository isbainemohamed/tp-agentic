"""A small, readable RAG stack: load -> chunk -> index -> retrieve -> generate.

Retrievers (all offline-capable, zero heavy deps):
* BM25Index      - lexical, classic
* HashingEmbedder + VectorIndex - dense-ish, offline
* APIEmbedder    - real embeddings through any OpenAI-compatible endpoint (OpenAI, Gemini, Ollama...)
* HybridIndex    - Reciprocal Rank Fusion of several indexes
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .llm import LLM
from .tools import Tool, tool

# ------------------------------------------------------------------ documents


@dataclass
class Chunk:
    id: str
    text: str
    source: str
    meta: dict = field(default_factory=dict)


def _read(p: Path) -> str:
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader  # pip install pypdf
        return "\n\n".join(page.extract_text() or "" for page in PdfReader(str(p)).pages)
    return p.read_text(encoding="utf-8", errors="ignore")


def load_documents(folder: str | Path, exts=(".md", ".txt", ".pdf")) -> list[tuple[str, str]]:
    """Read every .md / .txt / .pdf under `folder` (sub-folders included) -> [(file name, text)]."""
    docs = [(p.name, _read(p)) for p in sorted(Path(folder).rglob("*")) if p.suffix.lower() in exts]
    return [(n, t) for n, t in docs if t.strip()]


def chunk_text(text: str, source: str, size: int = 500, overlap: int = 80) -> list[Chunk]:
    """Paragraph-aware sliding window chunking (sizes in characters)."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, buf = [], ""
    for p in paras:
        if buf and len(buf) + len(p) > size:
            chunks.append(buf)
            buf = buf[-overlap:] + "\n" + p if overlap else p
        else:
            buf = f"{buf}\n\n{p}".strip()
    if buf:
        chunks.append(buf)
    return [Chunk(f"{source}#{i}", c, source) for i, c in enumerate(chunks)]


def build_chunks(docs: list[tuple[str, str]], **kw) -> list[Chunk]:
    return [c for name, text in docs for c in chunk_text(text, name, **kw)]


# ------------------------------------------------------------------ retrievers

_STOP = set("a an the of to in on for and or is are was were be by with as at it this that from what which how do does".split())


def tokenize(s: str) -> list[str]:
    return [t for t in re.findall(r"[a-zA-Z0-9àâçéèêëîïôûùüÿœ]+", s.lower()) if t not in _STOP]


class BM25Index:
    name = "bm25"

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.tf = [Counter(tokenize(c.text)) for c in chunks]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / max(len(chunks), 1)
        df = Counter(w for t in self.tf for w in t)
        n = len(chunks)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        q = tokenize(query)
        scores = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for w in q:
                if w in tf:
                    f = tf[w]
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            scores.append(s)
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [(self.chunks[i], scores[i]) for i in order if scores[i] > 0]


class HashingEmbedder:
    """Offline 'embedding': hashed bag of words + bigrams. Not semantic, but needs no model."""

    def __init__(self, dim: int = 512):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * self.dim
            toks = tokenize(t)
            for f in toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]:
                h = int(hashlib.md5(f.encode()).hexdigest(), 16)
                v[h % self.dim] += 1.0 if (h >> 64) & 1 else -1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out


class APIEmbedder:
    """Real embeddings via any OpenAI-compatible provider: APIEmbedder('openai', 'text-embedding-3-small'),
    APIEmbedder('ollama', 'nomic-embed-text'), APIEmbedder('gemini', 'text-embedding-004')."""

    def __init__(self, provider: str = "openai", model: str = "text-embedding-3-small"):
        from .llm import openai_client

        self.client, self.model = openai_client(provider, embedding=True), model

    def embed(self, texts: list[str]) -> list[list[float]]:
        r = self.client.embeddings.create(model=self.model, input=texts)
        vecs = [d.embedding for d in r.data]
        return [[x / (math.sqrt(sum(y * y for y in v)) or 1.0) for x in v] for v in vecs]


class VectorIndex:
    name = "vector"

    def __init__(self, chunks: list[Chunk], embedder=None):
        self.chunks, self.embedder = chunks, embedder or HashingEmbedder()
        self.vecs = self.embedder.embed([c.text for c in chunks])

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        q = self.embedder.embed([query])[0]
        sims = [sum(a * b for a, b in zip(q, v)) for v in self.vecs]
        order = sorted(range(len(sims)), key=lambda i: -sims[i])[:k]
        return [(self.chunks[i], sims[i]) for i in order if sims[i] > 0]


class HybridIndex:
    """Reciprocal Rank Fusion: score = sum 1/(60 + rank) over each retriever."""
    name = "hybrid"

    def __init__(self, indexes: list):
        self.indexes = indexes

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        fused: dict[str, float] = {}
        by_id: dict[str, Chunk] = {}
        for idx in self.indexes:
            for rank, (c, _) in enumerate(idx.search(query, k=k * 2)):
                fused[c.id] = fused.get(c.id, 0) + 1 / (60 + rank)
                by_id[c.id] = c
        top = sorted(fused, key=lambda i: -fused[i])[:k]
        return [(by_id[i], fused[i]) for i in top]


# ------------------------------------------------------------------ generation

RAG_PROMPT = """Answer the question using ONLY the context below. Cite sources like [source#chunk].
If the context does not contain the answer, say "I don't know based on the provided documents."

Context:
{context}

Question: {question}"""


def format_context(hits: list[tuple[Chunk, float]]) -> str:
    return "\n\n".join(f"[{c.id}]\n{c.text}" for c, _ in hits)


def rag_answer(llm: LLM, index, question: str, k: int = 4) -> dict:
    hits = index.search(question, k=k)
    prompt = RAG_PROMPT.format(context=format_context(hits), question=question)
    return {"answer": llm.ask(prompt), "sources": [c.id for c, _ in hits], "hits": hits}


def rag_tool(index, name: str = "search_docs", description: str = "Search the course knowledge base.") -> Tool:
    """Expose an index as a tool -> *agentic RAG* (the agent decides when/what to retrieve)."""

    @tool(name=name, description=description)
    def _search(query: str, k: int = 3) -> str:
        """Args:
            query: natural-language search query.
            k: number of passages to return.
        """
        hits = index.search(query, k=k)
        return format_context(hits) or "No results."

    return _search


# ------------------------------------------------------------------ evaluation


def hit_rate(index, qa: list[tuple[str, str]], k: int = 3) -> float:
    """qa = [(question, expected_source_name)]. Fraction where expected doc appears in top-k."""
    ok = sum(any(c.source == src for c, _ in index.search(q, k=k)) for q, src in qa)
    return ok / len(qa)


# ------------------------------------------------------------------ retrieval upgrades


def rewrite_query(llm: LLM, question: str, history: str = "") -> str:
    """Query rewriting: turn a messy / context-dependent customer message into a good search query."""
    return llm.ask(
        "Rewrite the customer message as a short, self-contained search query for a help-center search engine. "
        "Reply with the query only.\n"
        + (f"Conversation so far:\n{history}\n" if history else "")
        + f"Customer message: {question}").strip().strip('"')


def llm_rerank(llm: LLM, query: str, hits: list[tuple[Chunk, float]], top: int = 3) -> list[tuple[Chunk, float]]:
    """Reranking: retrieve wide (cheap), then let the LLM score each passage 0-10 and keep the best."""
    import json
    listing = "\n".join(f"{i}: {c.text[:400]}" for i, (c, _) in enumerate(hits))
    try:
        reply = llm.ask(f"Query: {query}\n\nPassages:\n{listing}\n\n"
                        "Score each passage 0-10 for how well it answers the query. "
                        f"Reply with a JSON list of {len(hits)} numbers only.")
        scores = json.loads(reply[reply.index("["): reply.rindex("]") + 1])
        order = sorted(range(len(hits)), key=lambda i: -scores[i])[:top]
        return [(hits[i][0], float(scores[i])) for i in order]
    except Exception:  # unparsable reply -> keep the original order
        return hits[:top]


def get_embedder():
    """Pick the embedder from the environment:

    1. EMBEDDING_MODEL="provider:model"  e.g. ollama:nomic-embed-text (free, local), gemini:gemini-embedding-001 (free tier)
    2. AZURE_OPENAI_EMBEDDING_DEPLOYMENT (Azure AI Foundry)
    3. otherwise the offline hashing embedder (works everywhere but is NOT semantic)
    """
    import os
    spec = os.getenv("EMBEDDING_MODEL")
    if spec and ":" in spec:
        provider, _, model = spec.partition(":")
        return APIEmbedder(provider, model)
    dep = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
    return APIEmbedder("azure", dep) if dep else HashingEmbedder()


def corrective_rag(llm: LLM, index, question: str, k: int = 3) -> dict:
    """Corrective RAG: grade the retrieved context; if it is not relevant, rewrite the query and retry once;
    if it still fails, admit it instead of guessing."""
    trail = []
    query = question
    for attempt in range(2):
        hits = index.search(query, k=k)
        verdict = llm.ask(f"Question: {question}\n\nContext:\n{format_context(hits)}\n\n"
                          "Does the context contain what is needed to answer? Reply 'yes' or 'no' only.")
        ok = bool(hits) and not verdict.strip().lower().startswith("no")
        trail.append({"query": query, "relevant": ok, "sources": [c.id for c, _ in hits]})
        if ok:
            prompt = RAG_PROMPT.format(context=format_context(hits), question=question)
            return {"answer": llm.ask(prompt), "trail": trail}
        query = rewrite_query(llm, question)
    return {"answer": "I could not find this in our help center. Let me connect you with a human agent.", "trail": trail}
