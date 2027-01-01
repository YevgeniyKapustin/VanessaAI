"""The line to her mind: JSON by lines, through SSH to the host."""

from __future__ import annotations

import asyncio
import base64
import json
from asyncio.subprocess import PIPE
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Any

# A minute of speech comes in one line.
_LINE = 16 * 1024 * 1024
_SSH = ("ssh", "-oBatchMode=yes", "-oServerAliveInterval=15")

type _Ends = tuple[asyncio.StreamReader, asyncio.StreamWriter]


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
    way = _through_ssh(host, port) if host else _here(port)
    async with way as (reader, writer):
        line = Line(reader, writer)
        try:
            yield line
        finally:
            line.close()


@asynccontextmanager
async def _here(port: int) -> AsyncIterator[_Ends]:
    yield await asyncio.open_connection("127.0.0.1", port, limit=_LINE)


@asynccontextmanager
async def _through_ssh(host: str, port: int) -> AsyncIterator[_Ends]:
    """SSH carries the line itself, so it ends with this program however that ends."""
    ssh = await asyncio.create_subprocess_exec(
        *_SSH, f"-W127.0.0.1:{port}", host, stdin=PIPE, stdout=PIPE, limit=_LINE
    )
    try:
        yield ssh.stdout, ssh.stdin
    finally:
        with suppress(ProcessLookupError):
            ssh.terminate()
        await ssh.wait()
