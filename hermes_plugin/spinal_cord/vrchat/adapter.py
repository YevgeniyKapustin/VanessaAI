"""VRChat as Hermes knows it: one more channel, with her body at its other end."""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from pathlib import Path
from typing import Any

from gateway.config import Platform, PlatformConfig
from gateway.platforms.base import BasePlatformAdapter, SendResult
from gateway.platforms.event import MessageEvent, MessageType
from hermes_constants import get_hermes_home

from ...brain.brainstem.scope import profile_scope
from ..platforms import VRCHAT
from . import ears
from .link import Link, Told
from .mouth import Mouth
from .place import ROOM, TITLE
from .room import Room

logger = logging.getLogger(__name__)

# The longest walk of hers, and the way of the answer.
_MOVING = 20.0


class VRChat(BasePlatformAdapter):
    SUPPORTS_MESSAGE_EDITING = False

    def __init__(self, config: PlatformConfig, room: Room) -> None:
        super().__init__(config=config, platform=Platform(VRCHAT))
        self._room = room
        self._home: Path = get_hermes_home()
        self._clips: asyncio.Queue[bytes] = asyncio.Queue()
        self._jobs: list[asyncio.Task[None]] = []
        self.link = Link(self._on_body)
        self._mouth = Mouth(self.link)

    async def connect(self, *, is_reconnect: bool = False) -> bool:
        del is_reconnect
        try:
            await self.link.open(int(self.config.extra["port"]))
        except OSError:
            logger.exception("the line for her body did not open")
            return False
        self._jobs = [
            asyncio.create_task(self._scoped(job))
            for job in (self._mouth.run, self._hear)
        ]
        self._room.enter(self)
        self._mark_connected()
        self._wire_plugin_handlers(None)
        return True

    async def disconnect(self) -> None:
        for job in self._jobs:
            job.cancel()
        await asyncio.gather(*self._jobs, return_exceptions=True)
        await self.link.close()
        self._mark_disconnected()

    async def send(
        self,
        chat_id: str,
        content: str,
        reply_to: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SendResult:
        del chat_id, reply_to, metadata
        if not self._mouth.say(content):
            return SendResult(success=False, error="her body is not there")
        return SendResult(success=True, message_id=_number())

    async def get_chat_info(self, chat_id: str) -> dict[str, Any]:
        del chat_id
        return {"name": TITLE, "type": "group"}

    async def move(self, how: str, **more: Any) -> bool:
        done = await self.link.ask(_MOVING, op="move", how=how, **more)
        return bool(done and done.get("done"))

    async def look(self) -> str:
        """Her eyes, opened on purpose."""
        found = await self.link.ask(_MOVING, op="look")
        if not found or not found.get("jpeg"):
            return ""
        self._room.sight.look(base64.b64decode(found["jpeg"]))
        return await self._room.sight.seen(_MOVING)

    def _on_body(self, told: Told) -> None:
        """What her body tells by itself."""
        if told["op"] == "here":
            self._room.open()
            logger.info("her body is here")
        elif told["op"] == "heard":
            self._clips.put_nowait(base64.b64decode(told["wav"]))
        elif told["op"] == "seen":
            self._room.sight.look(base64.b64decode(told["jpeg"]))

    async def _scoped(self, job: Any) -> None:
        """Her voice and her ears need the keys of this profile."""
        async with profile_scope(self._home):
            await job()

    async def _hear(self) -> None:
        """One after another: words keep their order."""
        while True:
            clip = await self._clips.get()
            try:
                if said := await ears.words(clip):
                    await self.handle_message(await self._event(said))
            except Exception:
                logger.warning("what was said did not reach her", exc_info=True)

    async def _event(self, said: str) -> MessageEvent:
        number, (speaker, name) = _number(), self._room.speaker()
        source = self.build_source(
            chat_id=str(ROOM),
            chat_name=TITLE,
            chat_type="group",
            user_id=str(speaker),
            user_name=name,
            message_id=number,
        )
        return MessageEvent(
            text=said,
            message_type=MessageType.TEXT,
            source=source,
            message_id=number,
            raw_message=await self._room.around(),
        )


def _number() -> str:
    """Messages have no ids there: the moment gives one."""
    return str(time.time_ns() // 1_000_000)
