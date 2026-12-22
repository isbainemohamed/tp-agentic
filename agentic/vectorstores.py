"""Production-grade vector stores with the SAME interface as BM25Index / VectorIndex: `.search(query, k)`.

* WeaviateIndex     - open-source vector DB, runs locally with `docker compose up -d` (see docker-compose.yml)
* AzureSearchIndex  - Azure AI Search (managed service, free tier available), hybrid keyword + vector search

Two modes for each store:
    WeaviateIndex(chunks, embedder)            UPLOAD: embed + store the chunks (reset=False -> replace only those files)
    WeaviateIndex(None, embedder)              CONNECT: use what is already stored, no upload, no re-embedding of documents
(same for AzureSearchIndex). `connect_index(embedder)` picks the store from $VECTOR_STORE.
"""
from __future__ import annotations

import os
import re
from urllib.parse import urlparse

from .rag import Chunk


# ------------------------------------------------------------------ Weaviate (local, open source)


def weaviate_client():
    """Connect to the local Weaviate started by docker-compose (WEAVIATE_URL, default http://localhost:8080)."""
    try:
        import weaviate
    except ModuleNotFoundError as e:
        import sys
        raise RuntimeError(f"Missing module '{e.name}' in THIS Python: {sys.executable}\n"
                           f"Install into exactly this interpreter:\n  {sys.executable} -m pip install weaviate-client") from e

    u = urlparse(os.getenv("WEAVIATE_URL", "http://localhost:8080"))
    try:
        return weaviate.connect_to_local(host=u.hostname or "localhost", port=u.port or 8080,
                                         grpc_port=int(os.getenv("WEAVIATE_GRPC_PORT", "50051")))
    except Exception as e:
        raise RuntimeError("Cannot reach Weaviate. Start it with:  docker compose up -d   "
                           f"(then wait ~10 s).  Original error: {e}") from e


class WeaviateIndex:
    """Hybrid search (BM25 + vector, fused inside the database) over a Weaviate collection."""
    name = "weaviate"

    def __init__(self, chunks: list[Chunk] | None, embedder, collection: str = "NovaShopKB", reset: bool = True,
                 alpha: float = 0.5):
        from weaviate.classes.config import Configure, DataType, Property
        from weaviate.classes.data import DataObject
        from weaviate.classes.query import Filter

        self.embedder, self.alpha = embedder, alpha
        self.client = weaviate_client()
        exists = self.client.collections.exists(collection)
        if chunks is None and not exists:
            raise RuntimeError(f"Weaviate collection '{collection}' is empty. Upload first: python scripts/ingest.py <folder>")
        if chunks is not None:
            if reset and exists:
                self.client.collections.delete(collection)
                exists = False
            if not exists:
                props = [Property(name="chunk_id", data_type=DataType.TEXT), Property(name="source", data_type=DataType.TEXT),
                         Property(name="text", data_type=DataType.TEXT)]
                try:   # weaviate-client >= 4.16
                    self.client.collections.create(collection, properties=props, vector_config=Configure.Vectors.self_provided())
                except (AttributeError, TypeError):
                    self.client.collections.create(collection, properties=props, vectorizer_config=Configure.Vectorizer.none())
            col = self.client.collections.get(collection)
            if exists:   # append mode: replace the files we are re-uploading (no duplicates)
                col.data.delete_many(where=Filter.by_property("source").contains_any(sorted({c.source for c in chunks})))
            vecs = embedder.embed([c.text for c in chunks])
            col.data.insert_many([DataObject(properties={"chunk_id": c.id, "source": c.source, "text": c.text}, vector=v)
                                  for c, v in zip(chunks, vecs)])
        self.col = self.client.collections.get(collection)

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        from weaviate.classes.query import MetadataQuery

        res = self.col.query.hybrid(query=query, vector=self.embedder.embed([query])[0], alpha=self.alpha,
                                    limit=k, return_metadata=MetadataQuery(score=True))
        return [(Chunk(o.properties["chunk_id"], o.properties["text"], o.properties["source"]), float(o.metadata.score or 0))
                for o in res.objects]

    def stats(self) -> dict:
        return {"store": "weaviate", "chunks": self.col.aggregate.over_all(total_count=True).total_count}

    def close(self):
        self.client.close()


# ------------------------------------------------------------------ Azure AI Search


class AzureSearchIndex:
    """Azure AI Search index with a vector field. `search()` runs hybrid (keyword + vector) like Weaviate.

    Needs AZURE_SEARCH_ENDPOINT and AZURE_SEARCH_KEY (admin key). The Free tier (1 index per service) is enough here.
    """
    name = "azure_search"

    def __init__(self, chunks: list[Chunk] | None, embedder, index_name: str | None = None, reset: bool = True):
        try:
            from azure.core.credentials import AzureKeyCredential
        except ModuleNotFoundError as e:
            import sys
            raise RuntimeError(f"Missing module '{e.name}' in THIS Python: {sys.executable}\n"
                               f"Install into exactly this interpreter:\n  {sys.executable} -m pip install azure-search-documents") from e
        from azure.search.documents import SearchClient
        from azure.search.documents.indexes import SearchIndexClient
        from azure.search.documents.indexes.models import (HnswAlgorithmConfiguration, SearchableField, SearchField,
                                                            SearchFieldDataType, SearchIndex, SimpleField,
                                                            VectorSearch, VectorSearchProfile)

        print("heyy %s", os.getenv("AZURE_SEARCH_ENDPOINT"))
        endpoint, key = os.getenv("AZURE_SEARCH_ENDPOINT").strip(), os.getenv("AZURE_SEARCH_KEY").strip()
        if not endpoint or not key:
            raise RuntimeError("Missing AZURE_SEARCH_ENDPOINT / AZURE_SEARCH_KEY in your .env file.")
        self.embedder = embedder
        name = index_name or os.getenv("AZURE_SEARCH_INDEX", "novashop-kb")
        cred = AzureKeyCredential(key)
        idx_client = SearchIndexClient(endpoint, cred)
        self.client = SearchClient(endpoint, name, cred)
        if chunks is None:   # CONNECT mode
            try:
                idx_client.get_index(name)
            except Exception as e:
                raise RuntimeError(f"Azure index '{name}' not found. Upload first: python scripts/ingest.py <folder>") from e
            return

        vecs = embedder.embed([c.text for c in chunks])
        if reset:
            try:
                idx_client.delete_index(name)
            except Exception:
                pass
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True),   # keys may not contain '#' or '.'
            SimpleField(name="chunk_id", type=SearchFieldDataType.String),
            SimpleField(name="source", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="text", type=SearchFieldDataType.String),
            SearchField(name="vector", type=SearchFieldDataType.Collection(SearchFieldDataType.Single), searchable=True,
                        vector_search_dimensions=len(vecs[0]), vector_search_profile_name="hnsw"),
        ]
        idx_client.create_or_update_index(SearchIndex(
            name=name, fields=fields,
            vector_search=VectorSearch(algorithms=[HnswAlgorithmConfiguration(name="hnsw-cfg")],
                                       profiles=[VectorSearchProfile(name="hnsw", algorithm_configuration_name="hnsw-cfg")])))
        if not reset:   # append mode: same chunk ids are overwritten, files that shrank leave stale chunks -> delete them
            for src in {c.source for c in chunks}:
                old = [{"id": d["id"]} for d in self.client.search(search_text="*", filter=f"source eq '{src}'", select=["id"], top=1000)]
                if old:
                    self.client.delete_documents(old)
        self.client.upload_documents([
            {"id": re.sub(r"[^A-Za-z0-9_\-=]", "_", c.id), "chunk_id": c.id, "source": c.source, "text": c.text, "vector": v}
            for c, v in zip(chunks, vecs)])

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        from azure.search.documents.models import VectorizedQuery

        vq = VectorizedQuery(vector=self.embedder.embed([query])[0], k_nearest_neighbors=k, fields="vector")
        res = self.client.search(search_text=query, vector_queries=[vq], top=k, select=["chunk_id", "source", "text"])
        return [(Chunk(r["chunk_id"], r["text"], r["source"]), float(r["@search.score"])) for r in res]

    def stats(self) -> dict:
        return {"store": "azure_search", "chunks": self.client.get_document_count()}


# ------------------------------------------------------------------ factories


def _store_name(store: str | None) -> str:
    return (store or os.getenv("VECTOR_STORE") or "memory").lower()


def make_vector_index(chunks: list[Chunk], embedder, store: str | None = None, reset: bool = True):
    """UPLOAD chunks to the store ($VECTOR_STORE: memory | weaviate | azure_search) and return a searchable index."""
    from .rag import BM25Index, HybridIndex, VectorIndex

    store = _store_name(store)
    if store == "weaviate":
        return WeaviateIndex(chunks, embedder, reset=reset)
    if store in ("azure_search", "azure"):
        return AzureSearchIndex(chunks, embedder, reset=reset)
    return HybridIndex([BM25Index(chunks), VectorIndex(chunks, embedder)])


def connect_index(embedder, store: str | None = None):
    """Use an index that was ALREADY uploaded (python scripts/ingest.py). No upload, no re-embedding of documents."""
    store = _store_name(store)
    if store == "weaviate":
        return WeaviateIndex(None, embedder)
    if store in ("azure_search", "azure"):
        return AzureSearchIndex(None, embedder)
    raise RuntimeError("VECTOR_STORE=memory lives only inside one Python process; set VECTOR_STORE=weaviate or azure_search "
                       "to keep an index between runs.")
