"""ConcurrencyLimiter unit tests."""

import asyncio

import pytest

from app.core.concurrency import ConcurrencyLimiter
from app.core.exceptions import ConcurrencyLimitError


async def test_slots_grant_up_to_max() -> None:
    limiter = ConcurrencyLimiter(2)
    async with limiter.slot(), limiter.slot():
        assert limiter.active == 2


async def test_excess_request_rejected_immediately() -> None:
    limiter = ConcurrencyLimiter(1)
    async with limiter.slot():
        with pytest.raises(ConcurrencyLimitError):
            async with limiter.slot():
                pass  # pragma: no cover


async def test_slot_released_after_exception() -> None:
    limiter = ConcurrencyLimiter(1)
    with pytest.raises(RuntimeError):
        async with limiter.slot():
            raise RuntimeError("boom")
    assert limiter.active == 0
    async with limiter.slot():
        assert limiter.active == 1


async def test_concurrent_tasks_share_slots_correctly() -> None:
    limiter = ConcurrencyLimiter(4)
    release = asyncio.Event()
    rejections = 0

    async def worker() -> None:
        nonlocal rejections
        try:
            async with limiter.slot():
                await release.wait()
        except ConcurrencyLimitError:
            rejections += 1

    tasks = [asyncio.create_task(worker()) for _ in range(6)]
    await asyncio.sleep(0.01)
    release.set()
    await asyncio.gather(*tasks)
    assert rejections == 2
    assert limiter.active == 0


def test_invalid_capacity_rejected() -> None:
    with pytest.raises(ValueError):
        ConcurrencyLimiter(0)
