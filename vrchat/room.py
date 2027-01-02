"""The room she is in, as her client writes it to its log: the world, who comes and who
goes, and in what avatar each of them is.

The game tells it nowhere else: a name hangs above a head only while she looks there.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

LOGS = Path.home() / "AppData/LocalLow/VRChat/VRChat"
# Her client is started with it, and writes so at the head of its log.
PROFILE = "--profile=1"
_BEAT = 1.0
type Tell = Callable[[dict[str, Any]], Awaitable[None]]

_TELLS = re.compile(
    r"\[Behaviour\] (?:"
    r"Entering Room: (?P<world>.+)"
    r"|(?P<out>OnLeftRoom)"
    r"|OnPlayerJoined (?P<came>.+?)(?: \(usr_[^)]*\))?"
    r"|OnPlayerLeft (?P<gone>.+?)(?: \(usr_[^)]*\))?"
    r"|Switching (?P<who>.+?) to avatar (?P<avatar>.+)"
    r'|Initialized PlayerAPI "(?P<me>.+)" is local'
    r")\s*$"
)


class Room:
    def __init__(self, log: Path) -> None:
        self._log = log
        self._read = 0
        self._me = self._world = ""
        # How many times she has come into a world: also into another room of the same one.
        self._entered = 0
        self._there: set[str] = set()
        self._worn: dict[str, str] = {}

    @property
    def others(self) -> dict[str, str]:
        """Who else is there, and in what avatar."""
        names = sorted(self._there - {self._me})
        return {name: self._worn.get(name, "") for name in names}

    async def live(self, tell: Tell) -> None:
        """``tell``: the room as it is now, and again each time it changes."""
        told = None
        while True:
            await asyncio.to_thread(self._go_on)
            now = {
                "world": self._world,
                "entered": self._entered,
                "avatar": self._worn.get(self._me, ""),
                "people": self.others,
            }
            if now != told:
                told = now
                logger.info("the room: %s", now)
                await tell(now)
            await asyncio.sleep(_BEAT)

    def _go_on(self) -> None:
        """What has been written since; the last line may not be whole yet."""
        with self._log.open("rb") as file:
            file.seek(self._read)
            fresh = file.read()
        whole = fresh.rfind(b"\n") + 1
        self._read += whole
        for line in fresh[:whole].decode("utf-8", "replace").splitlines():
            if found := _TELLS.search(line):
                self._take(**found.groupdict())

    def _take(
        self,
        *,
        world: str | None,
        out: str | None,
        came: str | None,
        gone: str | None,
        who: str | None,
        avatar: str | None,
        me: str | None,
    ) -> None:
        if world or out:
            self._world = world or ""
            self._entered += bool(world)
            self._there.clear()
        self._there |= {came} if came else set()
        self._there -= {gone} if gone else set()
        self._me = me or self._me
        if who and avatar:
            self._worn[who] = avatar


async def watch(tell: Tell) -> None:
    """For as long as her body lives."""
    if log := await asyncio.to_thread(hers):
        await Room(log).live(tell)
    logger.warning("her client writes no log: she does not know who is there")
    await asyncio.Event().wait()


def hers() -> Path | None:
    """The last one of her client, not of the owner's."""
    logs = sorted(LOGS.glob("output_log_*.txt"), key=born, reverse=True)
    return next((path for path in logs if is_hers(path)), None)


def is_hers(path: Path) -> bool:
    return PROFILE in path.read_text(encoding="utf-8", errors="replace")


def born(path: Path) -> float:
    return path.stat().st_birthtime
