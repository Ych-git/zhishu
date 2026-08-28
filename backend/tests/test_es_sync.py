from unittest.mock import AsyncMock

import pytest

from app.shared.es_sync import index_document


@pytest.mark.asyncio
async def test_index_document_normalizes_mysql_datetime(monkeypatch):
    index = AsyncMock()
    monkeypatch.setattr("app.shared.es_sync.es_client.index", index)

    await index_document("tickets", "ticket-1", {"created_at": "2026-08-10 06:57:46"})

    assert index.await_args.kwargs["body"]["created_at"] == "2026-08-10T06:57:46"


@pytest.mark.asyncio
async def test_index_document_propagates_errors_for_celery_retry(monkeypatch):
    monkeypatch.setattr(
        "app.shared.es_sync.es_client.index",
        AsyncMock(side_effect=RuntimeError("es unavailable")),
    )

    with pytest.raises(RuntimeError, match="es unavailable"):
        await index_document("tickets", "ticket-1", {})
