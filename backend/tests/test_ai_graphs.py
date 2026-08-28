"""Isolated tests for the LangGraph AI workflows."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.ai.schemas import DiagnosisOutput, RAGQueryOutput
from app.rag.service import RetrievedReference, RAGService


class _FakeChatModel:
    def __init__(self, *_args, **_kwargs):
        self._schema = None

    def with_structured_output(self, schema, **_kwargs):
        self._schema = schema
        return self

    def invoke(self, _messages):
        if self._schema is DiagnosisOutput:
            return DiagnosisOutput(
                category="系统故障-数据库异常",
                priority="P2",
                possible_causes=["连接池耗尽"],
                suggestions=["检查连接池配置"],
            )
        return RAGQueryOutput(solution=["检查连接池配置"], tips="先查看服务日志")


def _references(_self, _query, top_k=None):
    return [RetrievedReference(
        text="连接池耗尽时应检查 max_connections。",
        article_id="article-1",
        title="数据库连接池排查",
        score=0.91,
        metadata={"article_id": "article-1", "title": "数据库连接池排查"},
    )]


def test_diagnosis_graph_uses_retrieval_and_structured_output(monkeypatch):
    import langchain_openai
    from app.ai.graphs.diagnosis import run_diagnosis

    monkeypatch.setattr(langchain_openai, "ChatOpenAI", _FakeChatModel)
    monkeypatch.setattr(RAGService, "retrieve", _references)

    result = run_diagnosis("ticket-1", "Redis down", "cannot connect")

    assert result["workflow"] == "langgraph"
    assert result["category"] == "系统故障-数据库异常"
    assert result["related_knowledge"] == ["article-1"]
    assert result["references"][0]["article_id"] == "article-1"


def test_diagnosis_rejects_category_outside_business_taxonomy():
    with pytest.raises(ValidationError):
        DiagnosisOutput(category="TLS证书配置问题")


def test_rag_graph_returns_grounded_references(monkeypatch):
    import langchain_openai
    from app.ai.graphs.rag_query import run_rag_query

    monkeypatch.setattr(langchain_openai, "ChatOpenAI", _FakeChatModel)
    monkeypatch.setattr(RAGService, "retrieve", _references)

    result = run_rag_query("Redis 连接失败怎么办")

    assert result["workflow"] == "langgraph"
    assert result["query"] == "Redis 连接失败怎么办"
    assert result["solution"] == ["检查连接池配置"]
    assert result["references"] == [{"id": "article-1", "title": "数据库连接池排查", "type": "知识库"}]


def test_chroma_index_is_idempotent_and_retrievable(monkeypatch, tmp_path):
    import chromadb
    from llama_index.core import StorageContext, VectorStoreIndex
    from llama_index.core.embeddings import MockEmbedding
    from llama_index.vector_stores.chroma import ChromaVectorStore
    import app.rag.service as rag_module

    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    collection = client.get_or_create_collection("test_knowledge")
    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    embed_model = MockEmbedding(embed_dim=8)

    monkeypatch.setattr(
        rag_module,
        "_components",
        lambda: (VectorStoreIndex, vector_store, storage_context, embed_model),
    )
    rag_module._index.cache_clear()
    try:
        service = RAGService()
        article = {
            "id": "article-1",
            "title": "Redis 连接池排查",
            "content": "连接失败时检查连接池上限、超时时间和服务日志。",
            "version": 1,
        }

        assert service.index_article(article) == 1
        assert service.index_article(article) == 1
        assert collection.count() == 1

        result = service.retrieve("Redis 连接失败", top_k=1)
        assert len(result) == 1
        assert result[0].article_id == "article-1"
        assert result[0].title == "Redis 连接池排查"

        service.delete_article("article-1")
        assert collection.count() == 0
    finally:
        rag_module._index.cache_clear()
