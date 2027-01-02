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
from .company import Company
from .hearing import Hearing
from .link import Link, Told
from .mouth import Mouth
from .nerve import Nerve
from .place import ROOM, TITLE
from .room import Room

logger = logging.getLogger(__name__)

# The longest walk of hers, and the way of the answer.
_MOVING = 20.0
# How often she may feel that nobody speaks.
_BEAT = 1.0


class VRChat(BasePlatformAdapter):
    SUPPORTS_MESSAGE_EDITING = False

    def __init__(self, config: PlatformConfig, room: Room, nerve: Nerve) -> None:
        super().__init__(config=config, platform=Platform(VRCHAT))
        self._room = room
        self._nerve = nerve
        self._home: Path = get_hermes_home()
        self.company = Company()
        self._hearing = Hearing(self.company, self._heard)
        self._jobs: list[asyncio.Task[None]] = []
        # How awake her body knows her to be; None: not yet told.
        self._shown: float | None = None
        self.link = Link(self._on_body)
        self._mouth = Mouth(self.link, self.company, self._hearing.own_voice)

    async def connect(self, *, is_reconnect: bool = False) -> bool:
        del is_reconnect
        try:
            await self.link.open(int(self.config.extra["port"]))
        except OSError:
            logger.exception("the line for her body did not open")
            return False
        hearing = self._hearing
        jobs = (self._mouth.run, hearing.listen, hearing.pass_on, self._beside)
        self._jobs = [asyncio.create_task(self._scoped(job)) for job in jobs]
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
        return await self._room.sight.anew(_MOVING)

    def _on_body(self, told: Told) -> None:
        """What her body tells by itself."""
        known = {
            "here": self._on_here,
            "voice": self._on_voice,
            "heard": self._on_heard,
            "seen": self._on_seen,
            "where": self._on_where,
        }
        if takes := known.get(told["op"]):
            takes(told)

    def _on_here(self, told: Told) -> None:
        self._room.open(told.get("gestures", ()))
        self.company.alone()
        self._shown = None
        logger.info("her body is here")

    def _on_voice(self, _told: Told) -> None:
        self.company.voice()

    def _on_heard(self, told: Told) -> None:
        self._hearing.clip(base64.b64decode(told["wav"]))

    def _on_seen(self, told: Told) -> None:
        self._room.sight.look(base64.b64decode(told["jpeg"]))

    def _on_where(self, told: Told) -> None:
        if self._room.space.take(str(told["person"]), walks=bool(told["walks"])):
            self.company.moved()

    async def _scoped(self, job: Any) -> None:
        """Her voice and her ears need the keys of this profile."""
        async with profile_scope(self._home):
            await job()

    async def _heard(self, said: str) -> None:
        await self.handle_message(await self._event(said))

    async def _beside(self) -> None:
        """Somebody is with her and nobody speaks: sooner or later something comes."""
        while True:
            await asyncio.sleep(_BEAT)
            try:
                await self._beat(self._room.alertness())
            except Exception:
                logger.warning("nothing came to her", exc_info=True)

    async def _beat(self, alertness: float) -> None:
        # How awake she is stands on her face.
        level = round(alertness, 1)
        if level != self._shown and await self.link.tell(op="awake", level=level):
            self._shown = level
        if not self._is_taken():
            await self._quiet(self.company.presses(alertness, _BEAT))

    def _is_taken(self) -> bool:
        """She answers, a turn of hers goes on, or there is nobody to speak to."""
        taken = self._hearing.busy or bool(self._active_sessions)
        return taken or not (self.link.up and self._room.space.beside)

    async def _quiet(self, why: str) -> None:
        if not why:
            return
        await self.look()
        await self._nerve.quiet(await self._event(""), self, why)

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
            raw_message=await self._room.scene(),
        )


def _number() -> str:
    """Messages have no ids there: the moment gives one."""
    return str(time.time_ns() // 1_000_000)
