"""The line to the computer her body lives on.

It listens on this machine alone: the computer comes through its own SSH tunnel. One
body at a time, a line of JSON each way.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from contextlib import nullcontext, suppress
from itertools import count
from typing import Any

logger = logging.getLogger(__name__)

# A minute of speech or a picture comes in one line.
_LINE = 16 * 1024 * 1024
_HELLO = 10.0

type Told = dict[str, Any]


class Link:
    def __init__(
        self, heard: Callable[[Told], None], scope: Callable[[], Any] = nullcontext
    ) -> None:
        """``heard``: takes what the body tells by itself, in the ``scope`` of this
        profile: what it stirs in her needs the keys of her model."""
        self._heard = heard
        self._scope = scope
        self._server: asyncio.Server | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._asked: dict[int, asyncio.Future[Told]] = {}
        self._numbers = count(1)

    @property
    def up(self) -> bool:
        return self._writer is not None

    async def open(self, port: int) -> None:
        self._server = await asyncio.start_server(
            self._serve, "127.0.0.1", port, limit=_LINE
        )

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
        self._drop(self._writer)

    async def tell(self, **said: Any) -> bool:
        """False when no body is there to take it."""
        writer = self._writer
        if writer is None:
            return False
        try:
            writer.write(json.dumps(said).encode() + b"\n")
            await writer.drain()
        except ConnectionError:
            self._drop(writer)
            return False
        return True

    async def ask(self, timeout: float, **what: Any) -> Told | None:
        """The body's own answer to a request; None when none came."""
        number = next(self._numbers)
        answer = asyncio.get_running_loop().create_future()
        self._asked[number] = answer
        try:
            if not await self.tell(id=number, **what):
                return None
            return await asyncio.wait_for(answer, timeout)
        except TimeoutError:
            return None
        finally:
            del self._asked[number]

    async def _serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            # Anything else that finds this port does not speak so.
            hello = json.loads(await asyncio.wait_for(reader.readline(), _HELLO))
            if hello["op"] != "here":
                return
            self._drop(self._writer)
            self._writer = writer
            async with self._scope():
                self._heard(hello)
                await self._listen(reader)
        except (ValueError, KeyError, TypeError, TimeoutError, ConnectionError):
            logger.warning("the line to her body broke off", exc_info=True)
        finally:
            self._drop(writer)

    async def _listen(self, reader: asyncio.StreamReader) -> None:
        while line := await reader.readline():
            told = json.loads(line)
            asked = self._asked.get(told.get("id", 0))
            if asked is None:
                self._heard(told)
            elif not asked.done():
                asked.set_result(told)

    def _drop(self, writer: asyncio.StreamWriter | None) -> None:
        if writer is None:
            return
        with suppress(ConnectionError, RuntimeError):
            writer.close()
        if self._writer is writer:
            self._writer = None
            self._heard({"op": "gone"})
