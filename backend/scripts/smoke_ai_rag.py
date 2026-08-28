"""Real DeepSeek + SiliconFlow + Chroma smoke test.

Run from backend with production credentials configured:
    python -m scripts.smoke_ai_rag
"""

from __future__ import annotations

import json
import uuid

from app.ai.graphs import run_rag_query
from app.config import settings
from app.rag.service import RAGService, _components


def main() -> None:
    if settings.AI_MODE == "mock":
        raise SystemExit("AI_MODE must not be mock")
    if not settings.DEEPSEEK_API_KEY or not settings.SILICONFLOW_API_KEY:
        raise SystemExit("DEEPSEEK_API_KEY and SILICONFLOW_API_KEY are required")

    marker = uuid.uuid4().hex[:12]
    article_id = f"smoke-{marker}"
    query = f"smoke-{marker} 故障如何处理"
    service = RAGService()
    before = service.count()

    try:
        _VectorStoreIndex, _vector_store, _storage_context, embed_model = _components()
        embedding = embed_model.get_text_embedding(query)
        if len(embedding) != 1024:
            raise RuntimeError(f"Unexpected BGE-M3 dimension: {len(embedding)}")

        article = {
            "id": article_id,
            "title": f"Smoke test {marker}",
            "content": f"标识 smoke-{marker}。处理方法：检查配置并重启服务。",
            "version": 1,
        }
        first_chunks = service.index_article(article)
        after_first = service.count()
        second_chunks = service.index_article(article)
        after_second = service.count()
        if first_chunks <= 0 or second_chunks != first_chunks or after_second != after_first:
            raise RuntimeError("Chroma idempotency check failed")

        references = service.retrieve(query, top_k=5)
        if not any(item.article_id == article_id for item in references):
            raise RuntimeError("Indexed smoke article was not retrieved")

        answer = run_rag_query(query)
        if answer.get("workflow") != "langgraph" or not answer.get("solution"):
            raise RuntimeError("DeepSeek structured RAG answer check failed")

        print(json.dumps({
            "embedding_dimension": len(embedding),
            "chunks": first_chunks,
            "idempotent": after_first == after_second,
            "retrieved_article": article_id,
            "answer": answer,
        }, ensure_ascii=False, indent=2))
    finally:
        service.delete_article(article_id)
        if service.count() != before:
            raise RuntimeError("Smoke data cleanup failed")


if __name__ == "__main__":
    main()
