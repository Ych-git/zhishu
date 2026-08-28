"""Run async Celery task bodies on one event loop per worker process."""

import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from celery.signals import worker_process_shutdown

ResultT = TypeVar("ResultT")
_runner: asyncio.Runner | None = None


def run_async_task(coro: Coroutine[Any, Any, ResultT]) -> ResultT:
    global _runner
    if _runner is None:
        _runner = asyncio.Runner()
    return _runner.run(coro)


@worker_process_shutdown.connect
def close_async_runner(**_: object) -> None:
    global _runner
    if _runner is not None:
        _runner.close()
        _runner = None
