"""Concurrency limiting for resume generation.

The limiter grants at most ``max_concurrent`` render slots and rejects
excess requests immediately (no queueing) so callers receive a fast 429.

Safety: FastAPI handlers all run on a single asyncio event loop and the
check-and-increment below contains no ``await``, so it is atomic with
respect to other coroutines. CPU-bound rendering happens in worker
threads *while the slot is held*, keeping the loop free.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.core.exceptions import ConcurrencyLimitError


class ConcurrencyLimiter:
    """Non-blocking slot gate: acquire immediately or fail with 429."""

    def __init__(self, max_concurrent: int) -> None:
        if max_concurrent < 1:
            raise ValueError("max_concurrent must be >= 1")
        self._max = max_concurrent
        self._active = 0

    @property
    def max_concurrent(self) -> int:
        """Configured slot count."""
        return self._max

    @property
    def active(self) -> int:
        """Number of renders currently in flight."""
        return self._active

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[None]:
        """Acquire a render slot for the duration of the ``async with`` block.

        Raises:
            ConcurrencyLimitError: if all slots are busy.
        """
        if self._active >= self._max:
            raise ConcurrencyLimitError(
                f"Server is processing the maximum of {self._max} concurrent "
                "resume generations; retry shortly."
            )
        self._active += 1
        try:
            yield
        finally:
            self._active -= 1
