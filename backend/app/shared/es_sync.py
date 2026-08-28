"""ES 数据同步工具；写操作通过 Celery 异步投影到 Elasticsearch。"""

from datetime import datetime
import logging
import threading

from app.shared.elasticsearch import es_client

logger = logging.getLogger("zhishu.es_sync")


def _normalize_document(body: dict) -> dict:
    normalized = dict(body)
    created_at = normalized.get("created_at")
    if isinstance(created_at, str):
        try:
            normalized["created_at"] = datetime.fromisoformat(created_at).isoformat()
        except ValueError:
            pass
    return normalized

async def publish_sync(entity_type: str, entity_id: str, action: str, data: dict | None = None):
    """Enqueue a rebuildable Elasticsearch projection without blocking requests."""
    payload = {
        "entity_type": entity_type,
        "entity_id": entity_id,
        "action": action,
        "data": data,
    }

    def enqueue() -> None:
        try:
            from worker.tasks.business import es_sync
            es_sync.delay(payload)
        except Exception as exc:
            logger.warning("Celery ES sync enqueue failed: %s", exc)

    threading.Thread(target=enqueue, daemon=True, name="es-sync-publish").start()


async def index_document(index: str, doc_id: str, body: dict):
    """直接索引文档到 ES（消费者调用）"""
    try:
        await es_client.index(index=index, id=doc_id, body=_normalize_document(body))
        logger.debug(f"ES indexed: {index}/{doc_id}")
    except Exception as e:
        logger.error(f"ES index failed {index}/{doc_id}: {e}")
        raise


async def delete_document(index: str, doc_id: str):
    """从 ES 删除文档（消费者调用）"""
    try:
        await es_client.delete(index=index, id=doc_id, ignore=[404])
        logger.debug(f"ES deleted: {index}/{doc_id}")
    except Exception as e:
        logger.error(f"ES delete failed {index}/{doc_id}: {e}")
        raise


async def search_index(index: str, query: str, fields: list[str],
                       from_: int = 0, size: int = 10,
                       filter_conditions: dict | None = None) -> dict:
    """从 ES 搜索，支持 filter 条件过滤"""
    try:
        must_clause = [{"multi_match": {"query": query, "fields": fields}}]
        filter_clause = []
        if filter_conditions:
            for field, value in filter_conditions.items():
                filter_clause.append({"term": {field: value}})

        body = {
            "query": {
                "bool": {
                    "must": must_clause,
                    "filter": filter_clause if filter_clause else [],
                }
            },
            "from": from_,
            "size": size,
        }
        result = await es_client.search(index=index, body=body)
        hits = result["hits"]
        return {
            "total": hits["total"]["value"],
            "items": [{"id": h["_id"], **h["_source"]} for h in hits["hits"]],
        }
    except Exception as e:
        logger.warning(f"ES search failed: {e}")
        return {"total": 0, "items": []}


async def ensure_indexes():
    """确保 ES 索引存在（启动时调用）— ES 不可用时快速失败，不重试"""
    # 先快速探测 ES 是否可达（ping），不可达则直接跳过后续重试
    try:
        if not await es_client.ping():
            logger.warning("ES ping failed — skipping index init (ES may not be running)")
            return
    except Exception:
        logger.warning("ES ping error — skipping index init (ES may not be running)")
        return

    indexes = {
        "tickets": {
            "mappings": {
                "properties": {
                    "title": {"type": "text", "analyzer": "ik_max_word", "search_analyzer": "ik_smart"},
                    "description": {"type": "text", "analyzer": "ik_max_word", "search_analyzer": "ik_smart"},
                    "category": {"type": "keyword"},
                    "priority": {"type": "keyword"},
                    "status": {"type": "keyword"},
                    "creator_id": {"type": "keyword"},
                    "assignee_id": {"type": "keyword"},
                    "created_at": {"type": "date"},
                }
            }
        },
        "knowledge_articles": {
            "mappings": {
                "properties": {
                    "title": {"type": "text", "analyzer": "ik_max_word", "search_analyzer": "ik_smart"},
                    "content": {"type": "text", "analyzer": "ik_max_word", "search_analyzer": "ik_smart"},
                    "category_id": {"type": "keyword"},
                    "tags": {"type": "keyword"},
                    "status": {"type": "integer"},
                    "view_count": {"type": "integer"},
                    "author_id": {"type": "keyword"},
                    "created_at": {"type": "date"},
                }
            }
        },
    }

    for name, config in indexes.items():
        try:
            exists = await es_client.indices.exists(index=name)
            if not exists:
                await es_client.indices.create(index=name, body=config)
                logger.info(f"ES index created: {name}")
            else:
                logger.debug(f"ES index exists: {name}")
        except Exception as e:
            logger.error(f"ES ensure_index failed {name}: {e}")
