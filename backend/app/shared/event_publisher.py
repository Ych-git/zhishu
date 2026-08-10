"""业务事件发布器 — 发布领域事件到 RabbitMQ，解耦异步任务

MQ 不可用时自动降级为同步调用。
"""

import json
import logging

import aio_pika

from app.shared.rabbitmq import get_channel

logger = logging.getLogger("zhishu.events")

EXCHANGE_EVENTS = "zhishu.events"
EXCHANGE_DELAY = "zhishu.delay"           # 延迟交换机（holding queue 绑定到此）

# 关键事件 → 同步降级 handler 映射（MQ 不可用时直接调用）
_FALLBACK_MAP: dict[str, list[str]] = {}
_registered = False


def _ensure_registered():
    """延迟导入 handler 模块，触发 @on 装饰器注册"""
    global _registered, _FALLBACK_MAP
    if _registered:
        return
    import tasks.ai_tasks         # noqa: F401
    import tasks.payment_tasks    # noqa: F401
    import tasks.sync_tasks       # noqa: F401
    from tasks.consumer import ROUTES
    for queue_name, cfg in ROUTES.items():
        for rk in cfg["routing_keys"]:
            _FALLBACK_MAP.setdefault(rk, []).append(cfg["handler"])
    _registered = True


# 关键队列：发布方也声明，确保 consumer 未启动时消息不丢
_QUEUES_DECLARED = False
_DELAY_QUEUES_DECLARED: set[str] = set()
_KEY_QUEUES = [
    "ticket.created", "payment.success", "ticket.closed",
    "quotation.additional.created", "quotation.expired",
    "dispatch.timeout", "ticket.dispatched",
    "es.sync",
]


async def _ensure_queues(channel):
    """声明关键队列并绑定到 exchange，确保消息不会因无 consumer 而丢失"""
    global _QUEUES_DECLARED
    if _QUEUES_DECLARED:
        return
    exchange = await channel.declare_exchange(
        EXCHANGE_EVENTS, aio_pika.ExchangeType.TOPIC, durable=True
    )
    for name in _KEY_QUEUES:
        queue = await channel.declare_queue(name, durable=True)
        await queue.bind(exchange, routing_key=name)
        if name == "es.sync":
            await queue.bind(exchange, routing_key="es.sync.#")
    _QUEUES_DECLARED = True
    logger.info(f"Declared {len(_KEY_QUEUES)} event queues on publisher side")


# MQ 不可用时同步兜底的事件。注意：MQ 正常时也会同步执行，所以必须是幂等的。
# ticket.created / ticket.closed 不在此列——AI 诊断/总结由 MQ consumer 异步处理，
# 同步兜底会导致重复调用 Dify（事务未提交时幂等检查失效）。
_SYNC_EVENTS: set[str] = set()


async def publish_event(routing_key: str, payload: dict) -> bool:
    """发布业务事件。MQ 正常时走 consumer；MQ 不可用时关键事件走同步兜底。"""
    mq_ok = False
    try:
        channel = await get_channel()
        await _ensure_queues(channel)
        exchange = await channel.declare_exchange(
            EXCHANGE_EVENTS, aio_pika.ExchangeType.TOPIC, durable=True
        )
        message_body = json.dumps(payload, ensure_ascii=False, default=str)
        await exchange.publish(
            aio_pika.Message(
                body=message_body.encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            ),
            routing_key=routing_key,
        )
        mq_ok = True
        logger.debug(f"Event published: {routing_key}")
    except Exception as e:
        logger.warning(f"MQ publish skipped: {e}")

    # MQ 不可用时，同步兜底处理关键事件；handler 必须保持幂等。
    if not mq_ok and routing_key in _SYNC_EVENTS:
        await _fallback_sync(routing_key, payload)
    return mq_ok


async def publish_delayed_event(routing_key: str, payload: dict, ttl_ms: int) -> None:
    """发布延迟事件。消息先发送到 holding queue，TTL 到期后由 RabbitMQ 自动路由到目标队列。

    实现原理：per-message TTL + Dead Letter Exchange (DLX)。
    1. 消息发布到 EXCHANGE_DELAY，路由到 <routing_key>.delay 持有队列
    2. 消息在持有队列中等待 ttl_ms 毫秒后过期
    3. RabbitMQ 将过期消息 dead-letter 到 EXCHANGE_EVENTS（原事件交换机）
    4. EXCHANGE_EVENTS 根据原始 routing_key 投递到对应的业务队列

    Args:
        routing_key: 目标路由键（dead-letter 时使用），如 "dispatch.timeout"
        payload: 事件数据
        ttl_ms: 消息存活时间（毫秒），如 3600000 表示 1 小时
    """
    # 每种 routing_key 使用独立的持有队列，避免 DLX routing key 冲突
    queue_name = f"{routing_key}.delay"
    try:
        channel = await get_channel()
        # 声明延迟交换机
        delay_exchange = await channel.declare_exchange(
            EXCHANGE_DELAY, aio_pika.ExchangeType.TOPIC, durable=True
        )
        # 声明延迟持有队列：绑定 DLX 到事件交换机，dead-letter 时使用队列级 routing_key
        if queue_name not in _DELAY_QUEUES_DECLARED:
            queue = await channel.declare_queue(
                queue_name,
                durable=True,
                arguments={
                    "x-dead-letter-exchange": EXCHANGE_EVENTS,
                    "x-dead-letter-routing-key": routing_key,
                },
            )
            # 绑定到延迟交换机 — 缺少此步骤消息会被交换机丢弃
            await queue.bind(delay_exchange, routing_key=queue_name)
            _DELAY_QUEUES_DECLARED.add(queue_name)
        # 发布带 per-message TTL 的消息
        message_body = json.dumps(payload, ensure_ascii=False, default=str)
        await delay_exchange.publish(
            aio_pika.Message(
                body=message_body.encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                expiration=str(ttl_ms),
            ),
            routing_key=queue_name,
        )
        logger.info(f"Delayed event published: {routing_key}, ttl={ttl_ms}ms")
    except Exception as e:
        logger.warning(f"MQ delayed publish failed, fallback to sync: {e}")
        try:
            import asyncio
            from tasks.bid_tasks import handle_dispatch_timeout

            async def _run():
                try:
                    await handle_dispatch_timeout(payload, routing_key)
                except Exception as exc:
                    logger.error(f"延迟消息降级处理失败: {exc}")

            asyncio.create_task(_run())
        except Exception as fallback_err:
            # 硬编码降级：当前仅 dispatch.timeout 一种延迟事件，后续扩展时需改为通用路由机制
            logger.error(f"Fallback sync call also failed: {fallback_err}")


async def _fallback_sync(routing_key: str, payload: dict):
    """MQ 不可用时同步调用 handler，确保关键事件在请求返回前完成。"""
    _ensure_registered()
    handlers = _FALLBACK_MAP.get(routing_key, [])
    if not handlers:
        logger.warning(f"No fallback handler for {routing_key}")
        return
    for handler in handlers:
        try:
            await handler(payload, routing_key)
        except Exception as exc:
            logger.error(f"Fallback handler error [{routing_key}]: {exc}")
