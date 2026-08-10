"""Elasticsearch 客户端"""

from elasticsearch import AsyncElasticsearch
from app.config import settings

es_client = AsyncElasticsearch(
    hosts=[settings.ELASTICSEARCH_URL],
    request_timeout=3.0,   # 快速失败，避免 ES 不可用时长时间卡启动
    max_retries=0,         # 不自动重试，交给上层处理
    retry_on_timeout=False,
)


async def get_es() -> AsyncElasticsearch:
    return es_client
