"""What runs between the messages: posts, photos, her free time and sleep."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable, Iterable
from contextvars import Context
from pathlib import Path
from typing import Any

from .scope import gateway_loop

logger = logging.getLogger(__name__)

_BEAT_SECONDS = 30.0
Job = Callable[[], Awaitable[None]]
Scope = Callable[[], Any]


class Heart:
    def __init__(
        self, ctx: Any, jobs: Iterable[Job], scope: Scope = contextlib.nullcontext
    ) -> None:
        """``scope``: what a job runs in, the keys of the profile."""
        self._ctx = ctx
        self._jobs = tuple(jobs)
        self._scope = scope
        self._tasks: list[asyncio.Task] = []

    def start(self) -> None:
        """On the gateway loop, each time a channel opens."""
        logger.info("loaded %s", _version())
        self._begin()

    def wake(self) -> None:
        """From a turn of hers: the API of a gateway with several profiles is opened
        by the main one alone, the others never hear of it."""
        loop = gateway_loop()
        if loop is not None and not self._is_on():
            # A context of its own, or her life would run as a part of that turn.
            loop.call_soon_threadsafe(self._begin, context=Context())

    def _is_on(self) -> bool:
        return any(not task.done() for task in self._tasks)

    def _begin(self) -> None:
        if self._is_on():
            return
        self._tasks = [
            self._ctx.spawn_task(self._beat(job), name="vanessa:heart")
            for job in self._jobs
        ]

    async def _beat(self, job: Job) -> None:
        """One loop per job: a slow one, a reminder must not wait."""
        while True:
            await asyncio.sleep(_BEAT_SECONDS)
            try:
                async with self._scope():
                    await job()
            except Exception:
                logger.exception("background job failed")


def _version() -> str:
    """5.<commits> and the commit, as self_deploy.sh stamped them on this install."""
    stamp = Path(__file__).parents[2] / "VERSION"
    return stamp.read_text(encoding="utf-8").strip() if stamp.exists() else "dev"
