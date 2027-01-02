"""Her body in the room, as an answer of hers uses it."""

from __future__ import annotations

from typing import Any

from ...brain.cortex.bearings import Spot
from ..body import Known, Picture
from .mouth import Mouth
from .utterance import Utterance


class Flowing:
    """Sentences of one answer, each to be said while she thinks of the next."""

    def __init__(self, body: RoomBody, mouth: Mouth) -> None:
        self._body = body
        self._mouth = mouth
        self._one: Utterance | None = None

    async def say(self, sentence: str) -> bool:
        if self._one is None:
            # Whoever has gone on is not talked over.
            if not await self._body.free():
                return False
            self._one = await self._mouth.instead()
        return self._one.add(sentence)

    def done(self) -> None:
        if self._one is not None:
            self._one.end()


class RoomBody:
    """There is nothing to quote, to put a mark on or to press."""

    def __init__(self, event: Any, adapter: Any) -> None:
        self._event = event
        self._adapter = adapter
        # What they had said by then: it is that she answers.
        self._since = adapter.company.phrases

    @property
    def address(self) -> dict[str, Any]:
        return self._event.source.to_dict()

    def follow(self, first: RoomBody) -> None: ...

    def quote(self, *, on: bool) -> None: ...

    async def say(self, text: str, *, quote: bool = False) -> bool:
        del quote
        sent = await self._adapter.send(self._event.source.chat_id, text)
        return bool(sent.success)

    async def show(self, path: str) -> bool:
        del path
        return False

    async def play(self, path: str) -> int | None:
        del path

    async def react(self, emoji: str) -> None: ...

    async def sticker(self, tag: str) -> int | None:
        del tag

    def offer(self, answer: str, questions: tuple[str, ...], known: Known) -> None: ...

    async def move(self, how: str, **more: Any) -> bool:
        return await self._adapter.move(how, **more)

    async def picture(self) -> Picture | None:
        return await self._adapter.picture()

    async def photo(self) -> bytes | None:
        return await self._adapter.photo()

    async def reach(self, way: list[Spot], **how: Any) -> float | None:
        return await self._adapter.reach(way=way, **how)

    async def free(self) -> bool:
        return await self._adapter.company.free(self._since)

    def voice(self) -> Flowing:
        return Flowing(self, self._adapter.mouth)

    async def look(self) -> str:
        return await self._adapter.look()
