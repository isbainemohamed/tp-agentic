# Retrieval-Augmented Generation (RAG)

RAG grounds an LLM answer in external documents. The pipeline is: load documents, split them into chunks, index the chunks, retrieve the top-k chunks for a query, and generate an answer using only that context.

Chunking trade-off: small chunks are precise but lose context; large chunks keep context but add noise. Overlap between chunks prevents cutting an idea in half.

BM25 is a lexical retriever based on term frequency and inverse document frequency. It is excellent for exact keywords and rare terms. Dense retrieval uses embeddings and finds semantically similar text even without shared words.

Hybrid search combines lexical and dense retrieval, often with Reciprocal Rank Fusion (RRF), which sums 1/(60+rank) across retrievers.

Agentic RAG gives the retriever to the agent as a tool, so the agent decides when to search, rewrites the query, and can search several times. Evaluation metrics include hit rate at k, faithfulness and answer relevance.
