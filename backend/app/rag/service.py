"""RAG adapter. MySQL remains the source of truth; Chroma stores derived vectors."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.config import settings


@dataclass(frozen=True)
class RetrievedReference:
    text: str
    article_id: str | None
    title: str | None
    score: float | None
    metadata: dict


def _require_dependencies():
    try:
        import chromadb
        from llama_index.core import Document, StorageContext, VectorStoreIndex
        from llama_index.embeddings.openai import OpenAIEmbedding
        from llama_index.core.node_parser import SentenceSplitter
        from llama_index.vector_stores.chroma import ChromaVectorStore
    except ImportError as exc:
        raise RuntimeError("RAG dependencies are not installed; install requirements.txt") from exc
    return (
        chromadb, Document, StorageContext, VectorStoreIndex,
        OpenAIEmbedding, SentenceSplitter, ChromaVectorStore,
    )


def _components():
    (
        chromadb, _Document, StorageContext, VectorStoreIndex,
        OpenAIEmbedding, _SentenceSplitter, ChromaVectorStore,
    ) = _require_dependencies()
    if not settings.SILICONFLOW_API_KEY:
        raise RuntimeError("SILICONFLOW_API_KEY is required for BAAI/bge-m3 embeddings")
    if settings.CHROMA_MODE == "http":
        client = chromadb.HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
            ssl=settings.CHROMA_SSL,
        )
    elif settings.CHROMA_MODE == "persistent":
        client = chromadb.PersistentClient(path=settings.chroma_path_abs)
    else:
        raise RuntimeError(f"Unsupported CHROMA_MODE: {settings.CHROMA_MODE}")
    collection = client.get_or_create_collection(settings.CHROMA_COLLECTION)
    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    embed_model = OpenAIEmbedding(
        model_name=settings.EMBEDDING_MODEL,
        api_base=settings.SILICONFLOW_BASE_URL,
        api_key=settings.SILICONFLOW_API_KEY,
        embed_batch_size=32,
    )
    return VectorStoreIndex, vector_store, storage_context, embed_model


@lru_cache(maxsize=1)
def _index():
    VectorStoreIndex, vector_store, storage_context, embed_model = _components()
    return VectorStoreIndex.from_vector_store(
        vector_store, storage_context=storage_context, embed_model=embed_model
    )


class RAGService:
    def index_article(self, article: dict) -> int:
        """Index one published article; callers enforce publication state."""
        (
            _chromadb, Document, _StorageContext, _VectorStoreIndex,
            _OpenAIEmbedding, SentenceSplitter, _ChromaVectorStore,
        ) = _require_dependencies()
        text = f"{article.get('title', '')}\n\n{article.get('content', '')}".strip()
        if not text:
            return 0
        VectorStoreIndex, vector_store, storage_context, embed_model = _components()
        ref_doc_id = f"knowledge_article:{article.get('id')}"
        vector_store.delete(ref_doc_id)
        document = Document(id_=ref_doc_id, text=text, metadata={
            "article_id": article.get("id"),
            "title": article.get("title"),
            "category_id": article.get("category_id") or "",
            "version": article.get("version", 1),
            "status": 1,
        })
        splitter = SentenceSplitter(
            chunk_size=settings.RAG_CHUNK_SIZE,
            chunk_overlap=settings.RAG_CHUNK_OVERLAP,
            include_metadata=True,
            include_prev_next_rel=False,
        )
        nodes = splitter.get_nodes_from_documents([document])
        VectorStoreIndex(nodes, storage_context=storage_context, embed_model=embed_model)
        _index.cache_clear()
        return len(nodes)

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedReference]:
        if not query.strip():
            return []
        retriever = _index().as_retriever(similarity_top_k=top_k or settings.RAG_TOP_K)
        return [
            RetrievedReference(
                text=item.node.text,
                article_id=item.node.metadata.get("article_id"),
                title=item.node.metadata.get("title"),
                score=float(item.score) if item.score is not None else None,
                metadata=dict(item.node.metadata),
            )
            for item in retriever.retrieve(query)
        ]

    def delete_article(self, article_id: str) -> None:
        """Remove all chunks derived from one article."""
        _VectorStoreIndex, vector_store, _storage_context, _embed_model = _components()
        vector_store.delete(f"knowledge_article:{article_id}")
        _index.cache_clear()

    def count(self) -> int:
        """Return the current chunk count for health checks and smoke tests."""
        _VectorStoreIndex, vector_store, _storage_context, _embed_model = _components()
        return int(vector_store._collection.count())
