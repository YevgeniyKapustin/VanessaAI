"""What an avatar shows by a number: an emote, a pose, a face.

The emotes are what an avatar of VRChat usually has in its first menu. The poses are those of
GoGo Loco, a set of moves many avatars have; it takes them by the same parameter and holds
them by itself. The faces are ours (`Mood`), since those of the fingers OSC cannot reach.
"""

from __future__ import annotations

import asyncio
from collections.abc import Container

from vrchat.osc import Osc

EMOTE, MOOD, _LOCO = "VRCEmote", "Mood", "Go"
EMOTES = {
    "wave": 1,
    "clap": 2,
    "point": 3,
    "cheer": 4,
    "dance": 5,
    "backflip": 6,
    "sadness": 7,
    "die": 8,
}
POSES = {
    "sit down": 246,
    "sit with your legs out": 244,
    "sit on the edge": 253,
    "squat": 247,
    "lie down": 242,
    "lie on your side": 243,
    "lie on your belly": 239,
}
UP, _UP = "stand up", 255
FACES = {
    "smile": 1,
    "look angry": 2,
    "look afraid": 3,
    "look surprised": 4,
    "smirk": 5,
}
# A press of the menu, the time it takes to get up, and how long a face stays, in seconds.
_PRESS, _RISES, _STAYS = 1.0, 0.6, 4.0


def gestures(there: Container[str]) -> tuple[str, ...]:
    """``there``: the parameters the avatar has."""
    emotes = tuple(EMOTES) if EMOTE in there else ()
    return emotes + (tuple(FACES) if MOOD in there else ())


def poses(there: Container[str]) -> tuple[str, ...]:
    return (*POSES, UP) if _LOCO in there else ()


class Shows:
    def __init__(self, osc: Osc) -> None:
        self._osc = osc
        # The pose she is in; empty: she stands.
        self.pose = ""
        self._calm: asyncio.TimerHandle | None = None

    async def show(self, name: str) -> None:
        if name in FACES:
            self._face(FACES[name])
        elif name in EMOTES:
            # They are all made standing.
            await self.rise()
            await self._press(EMOTES[name])

    async def take(self, pose: str) -> bool:
        if pose == UP:
            await self.rise()
            return True
        if pose not in POSES:
            return False
        await self._press(POSES[pose])
        self.pose = pose
        return True

    async def rise(self) -> None:
        """Nobody walks sitting."""
        if self.pose:
            self.pose = ""
            await self._press(_UP)
            await asyncio.sleep(_RISES)

    def _face(self, number: int) -> None:
        """It goes by itself, and holds up nothing else."""
        if self._calm:
            self._calm.cancel()
        self._tell(MOOD, number)
        loop = asyncio.get_running_loop()
        self._calm = loop.call_later(_STAYS, self._tell, MOOD, 0)

    async def _press(self, number: int) -> None:
        self._tell(EMOTE, number)
        try:
            await asyncio.sleep(_PRESS)
        finally:
            self._tell(EMOTE, 0)

    def _tell(self, name: str, number: int) -> None:
        self._osc.send(f"/avatar/parameters/{name}", number)
