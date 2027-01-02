"""What she feels of her own movement: how far round she has turned and where she stands.

The game tells how fast her body goes and turns, whoever moved it, and this is added up:
so she knows her place with her eyes shut, and that something holds her.
"""

from __future__ import annotations

import asyncio
import math
import struct
import time
from collections.abc import Callable
from dataclasses import dataclass

from vrchat.osc import PORT

# What the game tells of a full turn of the stick, and the degrees a second it is.
_FULL, _TURNING = 960.0, 200.0
_ASIDE, _AHEAD, _ROUND = "VelocityX", "VelocityZ", "AngularY"
_FLOAT = 4

# Metres from where she stood at first: to the right of it and ahead.
type Place = tuple[float, float]


@dataclass(frozen=True)
class Stand:
    """Where she stands and how far round she is turned, in degrees to the right."""

    heading: float
    place: Place

    def off(self, side: float, metres: float) -> Place:
        """What is so many degrees to her right and so far."""
        to = math.radians(self.heading + side)
        right, ahead = self.place
        return right + metres * math.sin(to), ahead + metres * math.cos(to)

    def to(self, there: Place) -> tuple[float, float]:
        """How many degrees to her right it is, and how far."""
        right, ahead = there[0] - self.place[0], there[1] - self.place[1]
        side = around(math.degrees(math.atan2(right, ahead)) - self.heading)
        return side, math.hypot(right, ahead)


def around(degrees: float) -> float:
    """The same direction, by the shorter way round."""
    return (degrees + 180.0) % 360.0 - 180.0


class Balance(asyncio.DatagramProtocol):
    def __init__(self, *others: Callable[[str, float], None]) -> None:
        """``others``: each takes what the game tells beside her movement."""
        self._others = others
        self._stand = Stand(0.0, (0.0, 0.0))
        self._goes = {_ASIDE: 0.0, _AHEAD: 0.0, _ROUND: 0.0}
        self._since = time.monotonic()

    async def live(self) -> None:
        loop = asyncio.get_running_loop()
        here = ("127.0.0.1", PORT + 1)
        feels, _ = await loop.create_datagram_endpoint(lambda: self, local_addr=here)
        try:
            await loop.create_future()
        finally:
            feels.close()

    def datagram_received(self, data: bytes, _addr: object) -> None:
        name, value = _told(data)
        if name in self._goes:
            self._go_on()
            self._goes[name] = value
        else:
            for takes in self._others:
                takes(name, value)

    @property
    def stand(self) -> Stand:
        self._go_on()
        return self._stand

    def _go_on(self) -> None:
        """The game tells a speed once, and it goes on so."""
        now = time.monotonic()
        past, self._since = now - self._since, now
        heading = self._stand.heading + self._goes[_ROUND] / _FULL * _TURNING * past
        turned = Stand(heading, self._stand.place)
        aside, ahead = self._goes[_ASIDE], self._goes[_AHEAD]
        side = math.degrees(math.atan2(aside, ahead))
        gone = math.hypot(aside, ahead) * past
        self._stand = Stand(heading, turned.off(side, gone))


def _told(data: bytes) -> tuple[str, float]:
    """The last part of the address and its value, if that is a number."""
    address, _, rest = data.partition(b"\0")
    name = address.decode(errors="replace").rpartition("/")[2]
    if b",f" not in rest or len(data) < _FLOAT:
        return name, 0.0
    return name, struct.unpack(">f", data[-_FLOAT:])[0]
