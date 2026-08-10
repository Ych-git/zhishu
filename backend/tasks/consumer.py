"""MQ 消费者入口 — 连接 RabbitMQ 并分发事件到各 Handler

启动方式: python -m tasks.consumer
"""

import asyncio
import json
import logging

import aio_pika
from aiormq.exceptions import ChannelInvalidStateError

from app.config import settings
from app.shared.rabbitmq import get_connection

logger = logging.getLogger("zhishu.consumer")

EXCHANGE_EVENTS = "zhishu.events"
EXCHANGE_SYNC = "zhishu.sync"

ROUTES: dict[str, dict] = {}

def on(queue: str, routing_keys: list[str]):
    def decorator(fn):
        ROUTES[queue] = {"handler": fn, "routing_keys": routing_keys, "exchange": EXCHANGE_EVENTS}
        return fn
    return decorator


async def main():
    logging.basicConfig(
        level=logging.DEBUG if settings.DEBUG else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    import tasks.ai_tasks          # noqa: F401
    import tasks.payment_tasks     # noqa: F401
    import tasks.dispatch_tasks    # noqa: F401
    import tasks.quotation_tasks   # noqa: F401
    import tasks.sync_tasks        # noqa: F401
    import tasks.bid_tasks         # noqa: F401

    if not ROUTES:
        logger.warning("No handlers registered — check task imports")
        return

    logger.info(f"Starting consumer with {len(ROUTES)} queue(s): {list(ROUTES.keys())}")

    conn = await get_connection()
    async with conn:
        channel = await conn.channel()
        await channel.set_qos(prefetch_count=10)

        event_exchange = await channel.declare_exchange(
            EXCHANGE_EVENTS, aio_pika.ExchangeType.TOPIC, durable=True,
        )
        sync_exchange = await channel.declare_exchange(
            EXCHANGE_SYNC, aio_pika.ExchangeType.TOPIC, durable=True,
        )
        exchange_map = {
            EXCHANGE_EVENTS: event_exchange,
            EXCHANGE_SYNC: sync_exchange,
        }

        for queue_name, cfg in ROUTES.items():
            ex = exchange_map.get(cfg.get("exchange", EXCHANGE_EVENTS), event_exchange)
            queue = await channel.declare_queue(queue_name, durable=True)
            for rk in cfg["routing_keys"]:
                await queue.bind(ex, routing_key=rk)
                logger.info(f"  Bound: {queue_name} <- {rk}")

            handler = cfg["handler"]

            async def make_callback(h=handler):
                async def callback(message: aio_pika.IncomingMessage):
                    try:
                        body = json.loads(message.body.decode())
                    except Exception as exc:
                        logger.error(f"Poison message (invalid JSON) [{message.routing_key}]: {exc}")
                        await message.reject(requeue=False)
                        return

                    try:
                        logger.debug(f"Consumed: {message.routing_key} -> {body}")
                        await h(body, message.routing_key)
                        await message.ack()
                    except ChannelInvalidStateError:
                        # Channel 断开，无法 ack/nack；RabbitMQ 会在消费者重连后自动重新投递未确认消息
                        logger.warning(f"Channel closed for [{message.routing_key}], message will be redelivered on reconnect")
                        return
                    except Exception as exc:
                        if message.redelivered:
                            # 已重试过一次 — 永久拒绝，防止毒消息无限循环
                            logger.error(f"Message failed after retry [{message.routing_key}]: {exc}")
                            await message.reject(requeue=False)
                        else:
                            # 首次失败 — 重试一次
                            logger.warning(f"Handler error [{message.routing_key}], will retry: {exc}")
                            await message.nack(requeue=True)
                return callback

            await queue.consume(await make_callback(), no_ack=False)

        # 启动时扫描过期报价
        from tasks.quotation_tasks import check_expired_quotations
        await check_expired_quotations()

        # 启动时扫描过期派单（补偿丢失的延迟消息）
        from tasks.bid_tasks import check_expired_dispatches, run_dispatch_safety_scanner
        await check_expired_dispatches()
        # 启动兜底扫描器（DLX 的安全网）
        asyncio.create_task(run_dispatch_safety_scanner())

        logger.info("Consumer ready, waiting for messages...")
        await asyncio.Future()


async def run_consumer():
    """后台运行消费者（给 FastAPI lifespan 调用），可取消"""
    if not ROUTES:
        logger.warning("No handlers registered")
        return

    logger.info(f"Consumer starting: {len(ROUTES)} queue(s)")

    try:
        await _run_consumer_impl()
    except asyncio.CancelledError:
        logger.info("Consumer cancelled, shutting down gracefully")
    except Exception as exc:
        logger.error(f"Consumer crashed: {exc}", exc_info=True)


async def _run_consumer_impl():
    """消费者实现 — 带自动重连"""
    from app.shared.rabbitmq import get_connection as _get_conn

    while True:
        safety_task = None
        try:
            conn = await _get_conn()
            channel = await conn.channel()
            await channel.set_qos(prefetch_count=10)

            event_exchange = await channel.declare_exchange(
                EXCHANGE_EVENTS, aio_pika.ExchangeType.TOPIC, durable=True,
            )
            sync_exchange = await channel.declare_exchange(
                EXCHANGE_SYNC, aio_pika.ExchangeType.TOPIC, durable=True,
            )
            exchange_map = {EXCHANGE_EVENTS: event_exchange, EXCHANGE_SYNC: sync_exchange}

            for queue_name, cfg in ROUTES.items():
                ex = exchange_map.get(cfg.get("exchange", EXCHANGE_EVENTS), event_exchange)
                queue = await channel.declare_queue(queue_name, durable=True)
                for rk in cfg["routing_keys"]:
                    await queue.bind(ex, routing_key=rk)

                h = cfg["handler"]

                async def make_callback(h=h):
                    async def callback(message: aio_pika.IncomingMessage):
                        try:
                            body = json.loads(message.body.decode())
                        except Exception as exc:
                            logger.error(f"Poison message (invalid JSON) [{message.routing_key}]: {exc}")
                            await message.reject(requeue=False)
                            return

                        try:
                            await h(body, message.routing_key)
                            await message.ack()
                        except ChannelInvalidStateError:
                            logger.warning(f"Channel closed for [{message.routing_key}], message will be redelivered on reconnect")
                            return
                        except Exception as exc:
                            if message.redelivered:
                                logger.error(f"Message failed after retry [{message.routing_key}]: {exc}")
                                await message.reject(requeue=False)
                            else:
                                logger.warning(f"Handler error [{message.routing_key}], will retry: {exc}")
                                await message.nack(requeue=True)
                    return callback

                await queue.consume(await make_callback(), no_ack=False)
                logger.debug(f"  Consumer bound: {queue_name}")

            from tasks.quotation_tasks import check_expired_quotations
            await check_expired_quotations()

            # 启动时扫描过期派单（补偿丢失的延迟消息）
            from tasks.bid_tasks import check_expired_dispatches, run_dispatch_safety_scanner
            await check_expired_dispatches()
            # 启动兜底扫描器（DLX 的安全网）
            safety_task = asyncio.create_task(run_dispatch_safety_scanner())

            logger.info("Consumer ready, waiting for messages...")
            await asyncio.Event().wait()

        except asyncio.CancelledError:
            logger.info("Consumer cancelled")
            if safety_task:
                safety_task.cancel()
            break
        except Exception as exc:
            logger.error(f"Consumer connection lost: {exc}, reconnecting in 5s...")
            await asyncio.sleep(5)


if __name__ == "__main__":
    import sys
    print(
        "\n  ⚠️  MQ 消费者已集成到 FastAPI lifespan 中，随 uvicorn 自动启动。\n"
        "      无需手动运行 python -m tasks.consumer。\n"
        "      直接启动后端即可：uvicorn app.main:app --reload --port 8000\n"
    , file=sys.stderr)
    sys.exit(1)
