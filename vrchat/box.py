"""The words above her head, for the eyes alone: what she says aloud does not go there."""

from __future__ import annotations

import asyncio

from vrchat.osc import Osc

# At most so many letters at once, and a new piece not too often.
_BOX, _READING = 144, 3.5


class Box:
    def __init__(self, osc: Osc) -> None:
        self._osc = osc
        self._writing: asyncio.Task[None] | None = None

    def write(self, text: str) -> None:
        """A long phrase goes by parts."""
        if self._writing is not None:
            self._writing.cancel()
        self._writing = asyncio.create_task(self._show(parts(text)))

    def thinking(self, *, on: bool) -> None:
        self._osc.send("/chatbox/typing", on)

    async def _show(self, texts: list[str]) -> None:
        for text in texts:
            # At once, without the keyboard and without the sound of it.
            self._osc.send("/chatbox/input", text, True, False)
            await asyncio.sleep(_READING)


def parts(text: str) -> list[str]:
    """Cut between words, each part fits the box."""
    found = [""]
    for word in text.split():
        line = f"{found[-1]} {word}".strip()
        if len(line) <= _BOX:
            found[-1] = line
        else:
            found.append(word[:_BOX])
    return [part for part in found if part]
