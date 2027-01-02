"""What her body tells by itself, each to the part of her that has to know it."""

from __future__ import annotations

import base64
import logging

from ...brain.cortex.bearings import Stand
from ...brain.cortex.beside import Where
from ...brain.cortex.space import Space
from ...brain.hippocampus.floor import Ray
from ..body import Picture
from .company import Company
from .hearing import Hearing
from .link import Told
from .mouth import Mouth
from .packing import unpacked
from .room import Room

logger = logging.getLogger(__name__)


def stand(told: Told) -> Stand:
    """How she stood when her body told it."""
    right, ahead = told["place"]
    return Stand(float(told["heading"]), (float(right), float(ahead)))


def picture(told: Told) -> Picture:
    return Picture(
        jpeg=base64.b64decode(told["jpeg"]),
        stand=stand(told),
        **{name: float(told[name]) for name in ("up", "sight", "wide", "height")},
    )


class Senses:
    def __init__(
        self, room: Room, company: Company, hearing: Hearing, mouth: Mouth
    ) -> None:
        self._room = room
        self._space: Space = room.space
        self._company = company
        self._hearing = hearing
        self._mouth = mouth
        # How awake her body knows her to be; None: not yet told.
        self.awake: float | None = None
        self._space.sight.startles = company.moved
        self._space.fails = company.failed

    def take(self, told: Told) -> None:
        known = {
            "here": self._here,
            "able": self._room.able,
            "gone": self._gone,
            "voice": lambda _: self._hearing.begins(),
            "sound": self._sound,
            "heard": lambda _: self._hearing.ends(),
            "over": self._mouth.over,
            "seen": self._seen,
            "where": self._where,
            "held": lambda told: self._space.held(stand(told)),
            "feels": self._feels,
            "touch": self._touch,
            "room": self._with,
        }
        if takes := known.get(told["op"]):
            takes(told)

    def _here(self, told: Told) -> None:
        self._room.open()
        self._room.able(told)
        self._company.alone()
        self.awake = None
        logger.info("her body is here")

    def _gone(self, _told: Told) -> None:
        self._hearing.ends()
        self._mouth.gone()
        self._space.leave()
        logger.info("her body is gone")

    def _sound(self, told: Told) -> None:
        self._hearing.sound(unpacked(told["packed"], told["last"], told["size"]))

    def _seen(self, told: Told) -> None:
        self._space.look(picture(told))

    def _feels(self, told: Told) -> None:
        rays = [
            Ray(int(side), float(metres), bool(hits), bool(low))
            for side, metres, hits, low in told["rays"]
        ]
        self._space.felt(stand(told), rays)

    def _touch(self, told: Told) -> None:
        places = {
            str(place): bool(strokes) for place, strokes in told["places"].items()
        }
        if news := self._space.touched(places):
            self._company.moved(news)

    def _where(self, told: Told) -> None:
        names = ("side", "metres", "seen", "walks")
        pose = str(told.get("pose", ""))
        where = Where(**{name: told[name] for name in names}, pose=pose)
        if news := self._space.take(where, stand(told)):
            self._company.moved(news)

    def _with(self, told: Told) -> None:
        world, avatar = str(told["world"]), str(told["avatar"])
        entered = int(told.get("entered", 0))
        if news := self._space.room(world, avatar, dict(told["people"]), entered):
            self._company.moved(news)
