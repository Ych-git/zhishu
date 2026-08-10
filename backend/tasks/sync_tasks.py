"""ES 同步消费者 — 消费 es.sync.# 事件，实际写入 Elasticsearch"""

import json
import logging

from app.shared.es_sync import index_document, delete_document
from tasks.consumer import on

logger = logging.getLogger("zhishu.sync_tasks")

# 实体类型 → ES 索引名
INDEX_MAP = {
    "ticket": "tickets",
    "knowledge_article": "knowledge_articles",
}


@on("es.sync", ["es.sync.#"])
async def handle_es_sync(payload: dict, routing_key: str):
    entity_type = payload.get("entity_type")
    entity_id = payload.get("entity_id")
    action = payload.get("action")
    data = payload.get("data")

    index = INDEX_MAP.get(entity_type)
    if not index:
        logger.debug(f"ES sync skipped (unknown type): {entity_type}")
        return

    if action == "delete":
        await delete_document(index, entity_id)
        logger.debug(f"ES deleted: {index}/{entity_id}")
    elif action in ("create", "update") and data:
        await index_document(index, entity_id, data)
        logger.debug(f"ES indexed: {index}/{entity_id} [{action}]")
    else:
        logger.warning(f"ES sync unknown action: {action} for {entity_type}:{entity_id}")
