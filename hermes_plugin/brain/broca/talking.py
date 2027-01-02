"""She talks while she thinks: a sentence is said as soon as it is written.

Whoever hears her need not wait for the last word, and who cuts her short stops the
thought too.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import aclosing

from ...spinal_cord.body import Voice
from ..cortex.live import written
from .flow import Flow


class Talking:
    """Of one answer."""

    def __init__(self, voice: Voice, clean: Callable[[str], str]) -> None:
        """``clean``: how a sentence of hers may be heard."""
        self._voice = voice
        self._clean = clean
        self._said: list[str] = []

    async def answer(self, messages: list[dict[str, str]], timeout: float) -> str:
        """All of it as it was written, or only what she had said when she was cut short."""
        try:
            return await self._answer(messages, timeout)
        finally:
            self._voice.done()

    async def _answer(self, messages: list[dict[str, str]], timeout: float) -> str:
        flow, whole = Flow(), ""
        async with aclosing(written(messages, timeout)) as pieces:
            async for piece in pieces:
                whole += piece
                if not await self._say(flow.feed(piece)):
                    return self._short()
        return whole if await self._say(flow.flush()) else self._short()

    async def _say(self, sentences: list[str]) -> bool:
        for sentence in filter(None, map(self._clean, sentences)):
            if not await self._voice.say(sentence):
                return False
            self._said.append(sentence)
        return True

    def _short(self) -> str:
        return f"SAY {' '.join(self._said)}" if self._said else "PASS"
