"""ES 数据同步工具 — 通过 RabbitMQ 异步同步 MySQL 变更到 Elasticsearch"""

import json
import logging

import aio_pika

from app.shared.rabbitmq import get_channel
from app.shared.elasticsearch import es_client

logger = logging.getLogger("zhishu.es_sync")

EXCHANGE_SYNC = "zhishu.sync"
QUEUE_ES_SYNC = "es.sync"


async def publish_sync(entity_type: str, entity_id: str, action: str, data: dict | None = None):
    """发布 ES 同步事件到 RabbitMQ（异步，不阻塞主流程）"""
    try:
        channel = await get_channel()

        # 声明同步交换机
        exchange = await channel.declare_exchange(EXCHANGE_SYNC, aio_pika.ExchangeType.TOPIC, durable=True)

        routing_key = f"es.sync.{entity_type}.{action}"
        message_body = json.dumps({
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "data": data,
        }, ensure_ascii=False, default=str)

        await exchange.publish(
            aio_pika.Message(body=message_body.encode(), delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
            routing_key=routing_key,
        )
        logger.debug(f"ES sync event published: {action} {entity_type}:{entity_id}")

    except Exception as e:
        # ES 同步失败不影响主流程
        logger.warning(f"ES sync publish failed (non-critical): {e}")


async def index_document(index: str, doc_id: str, body: dict):
    """直接索引文档到 ES（消费者调用）"""
    try:
        await es_client.index(index=index, id=doc_id, body=body)
        logger.debug(f"ES indexed: {index}/{doc_id}")
    except Exception as e:
        logger.error(f"ES index failed {index}/{doc_id}: {e}")


async def delete_document(index: str, doc_id: str):
    """从 ES 删除文档（消费者调用）"""
    try:
        await es_client.delete(index=index, id=doc_id, ignore=[404])
        logger.debug(f"ES deleted: {index}/{doc_id}")
    except Exception as e:
        logger.error(f"ES delete failed {index}/{doc_id}: {e}")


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
