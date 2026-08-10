"""RabbitMQ 连接管理 (aio-pika)"""

import aio_pika
import time
from app.config import settings

_connection: aio_pika.RobustConnection | None = None
_channel: aio_pika.RobustChannel | None = None
_disabled_until = 0.0


async def get_connection() -> aio_pika.RobustConnection:
    global _connection, _disabled_until
    now = time.monotonic()
    if now < _disabled_until:
        raise ConnectionError("RabbitMQ temporarily unavailable")
    if _connection is None or _connection.is_closed:
        try:
            _connection = await aio_pika.connect_robust(
                settings.RABBITMQ_URL,
                timeout=settings.RABBITMQ_CONNECT_TIMEOUT,
            )
        except Exception:
            _disabled_until = time.monotonic() + settings.RABBITMQ_RETRY_COOLDOWN
            raise
    return _connection


async def get_channel() -> aio_pika.RobustChannel:
    global _channel
    if _channel is None or _channel.is_closed:
        conn = await get_connection()
        _channel = await conn.channel()
    return _channel


async def close_rabbitmq():
    global _connection, _channel, _disabled_until
    if _channel and not _channel.is_closed:
        await _channel.close()
    if _connection and not _connection.is_closed:
        await _connection.close()
    _channel = None
    _connection = None
    _disabled_until = 0.0
