"""The line to her mind: JSON by lines, through an SSH tunnel to the host."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Any

logger = logging.getLogger(__name__)

# A minute of speech comes in one line.
_LINE = 16 * 1024 * 1024
_TUNNEL = (
    "ssh",
    "-N",
    "-oBatchMode=yes",
    "-oExitOnForwardFailure=yes",
    "-oServerAliveInterval=15",
)
# The tunnel needs a moment before its port answers.
_TRIES, _PAUSE = 20, 0.5


class Line:
    def __init__(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        self._reader = reader
        self._writer = writer

    async def tell(self, op: str, **more: Any) -> None:
        told = {
            name: base64.b64encode(value).decode()
            if isinstance(value, bytes)
            else value
            for name, value in more.items()
        }
        self._writer.write(json.dumps({"op": op, **told}).encode() + b"\n")
        await self._writer.drain()

    async def orders(self) -> AsyncIterator[dict[str, Any]]:
        """What her mind wants of the body; ends with the line."""
        while line := await self._reader.readline():
            yield json.loads(line)

    def close(self) -> None:
        self._writer.close()


@asynccontextmanager
async def open_line(host: str, port: int) -> AsyncIterator[Line]:
    """``host``: as SSH knows it; empty when her mind is on this very machine."""
    async with _tunnel(host, port):
        line = Line(*await _reached(port))
        try:
            yield line
        finally:
            line.close()


@asynccontextmanager
async def _tunnel(host: str, port: int) -> AsyncIterator[None]:
    if not host:
        yield
        return
    ssh = await asyncio.create_subprocess_exec(
        *_TUNNEL, f"-L127.0.0.1:{port}:127.0.0.1:{port}", host
    )
    try:
        yield
    finally:
        with suppress(ProcessLookupError):
            ssh.terminate()
        await ssh.wait()


async def _reached(port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    for _ in range(_TRIES):
        with suppress(ConnectionError):
            return await asyncio.open_connection("127.0.0.1", port, limit=_LINE)
        await asyncio.sleep(_PAUSE)
    raise ConnectionError(f"her mind does not answer on port {port}")
