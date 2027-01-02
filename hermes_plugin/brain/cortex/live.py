"""The answer of her model as it is written, not when it is all there.

In a live talk nobody thinks a phrase over to its end before the first word, and nobody
weighs it for long: the model does no thinking of its own here.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import closing
from itertools import takewhile
from typing import Any

_LIVE = "vanessa_live"

type _Messages = list[dict[str, str]]


def register(ctx: Any) -> None:
    ctx.register_auxiliary_task(
        _LIVE,
        display_name="Vanessa: a live talk",
        description="Answers at once where people hear her voice",
        defaults={"reasoning_effort": "none"},
    )


async def written(messages: _Messages, timeout: float) -> AsyncIterator[str]:
    """Piece by piece. Closed before the end, it stops the model."""
    loop, stop = asyncio.get_running_loop(), threading.Event()
    pieces: asyncio.Queue[str | None] = asyncio.Queue()

    def tell(piece: str) -> None:
        loop.call_soon_threadsafe(pieces.put_nowait, piece)

    def ends(reading: asyncio.Task[None]) -> None:
        # Looked at here, or the loop complains when nobody waits for it any more.
        _ = reading.cancelled() or reading.exception()
        pieces.put_nowait(None)

    reading = asyncio.create_task(
        asyncio.to_thread(_read, messages, timeout, tell, stop)
    )
    reading.add_done_callback(ends)
    try:
        while (piece := await pieces.get()) is not None:
            yield piece
        await reading
    finally:
        stop.set()


def _read(
    messages: _Messages,
    timeout: float,
    tell: Callable[[str], None],
    stop: threading.Event,
) -> None:
    from agent.auxiliary_client import call_llm

    stream = call_llm(_LIVE, messages=messages, timeout=timeout, stream=True)
    if hasattr(stream, "choices"):
        # There are models that cannot give it in pieces.
        tell(stream.choices[0].message.content or "")
        return
    with closing(stream):
        for chunk in takewhile(lambda _: not stop.is_set(), stream):
            tell(_text(chunk))


def _text(chunk: Any) -> str:
    """The last one has only numbers in it."""
    delta = chunk.choices[0].delta if chunk.choices else None
    return getattr(delta, "content", None) or ""
