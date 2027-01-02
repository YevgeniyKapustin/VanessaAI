"""One thing she says aloud: its words, and how many of them have been heard."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

# What she would say in a second, in characters, where nobody has measured it.
_PACE = 14.0


@dataclass(slots=True)
class Part:
    """What her voice makes in one breath."""

    text: str
    # So much of its sound has gone to her body, and whether that is all of it.
    seconds: float = 0.0
    whole: bool = False

    @property
    def lasts(self) -> float:
        if self.whole:
            return self.seconds
        return max(self.seconds, len(self.text) / _PACE)


class Utterance:
    def __init__(self, number: int) -> None:
        self.number = number
        self.parts: list[Part] = []
        # Her body has begun to say it, and nobody hears any more of it.
        self.begun = self.cut = False
        # What was to be said after it, and is dropped with it.
        self._behind: list[str] = []
        self._ready: asyncio.Queue[str | None] = asyncio.Queue()
        self._ended = False
        # How many seconds of it have sounded; known once it is over.
        self.played: asyncio.Future[float] = asyncio.get_running_loop().create_future()

    def add(self, text: str) -> bool:
        """False: she has been cut short, it is not said any more."""
        if not self.cut:
            self._ready.put_nowait(text)
        return not self.cut

    def end(self) -> None:
        """All of its words are there."""
        self._ready.put_nowait(None)

    def stop(self) -> None:
        """Her body does not go on with it."""
        self.cut = True
        self.end()

    def drop(self, later: Utterance) -> None:
        later.stop()
        self._behind += later.unspoken()

    def over(self, played: float) -> None:
        if not self.played.done():
            self.played.set_result(played)

    async def next(self) -> Part | None:
        """All that is ready by now in one breath: it sounds better than in pieces."""
        if self._ended or (text := await self._ready.get()) is None:
            return None
        words = [text]
        while not self._ready.empty() and not self._ended:
            more = self._ready.get_nowait()
            self._ended = more is None
            words += [more] if more else []
        self.parts.append(Part(" ".join(words)))
        return None if self.cut else self.parts[-1]

    def heard(self) -> tuple[str, str]:
        """What of it has been said, and what was left."""
        if not self.cut:
            return " ".join(part.text for part in self.parts), ""
        left = self.played.result()
        said: list[str] = []
        rest: list[str] = []
        for part in self.parts:
            words = part.text.split()
            share = min(1.0, left / part.lasts) if part.lasts else 1.0
            left = max(0.0, left - part.lasts)
            until = round(len(words) * share)
            said += words[:until]
            rest += words[until:]
        return " ".join(said), " ".join(rest + self.unspoken() + self._behind)

    def unspoken(self) -> list[str]:
        waiting: list[str] = []
        while not self._ready.empty():
            waiting += [text] if (text := self._ready.get_nowait()) else []
        return waiting
