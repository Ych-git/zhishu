import asyncio

from worker.async_runner import close_async_runner, run_async_task


async def _loop_id() -> int:
    return id(asyncio.get_running_loop())


def test_worker_reuses_event_loop_between_tasks() -> None:
    try:
        assert run_async_task(_loop_id()) == run_async_task(_loop_id())
    finally:
        close_async_runner()
