"""What her body tells by itself, each to the part of her that has to know it."""

from __future__ import annotations

import base64
import logging

from ...brain.cortex.space import Space, Where
from .company import Company
from .hearing import Hearing
from .link import Told
from .room import Room

logger = logging.getLogger(__name__)


class Senses:
    def __init__(self, room: Room, company: Company, hearing: Hearing) -> None:
        self._room = room
        self._space: Space = room.space
        self._company = company
        self._hearing = hearing
        # How awake her body knows her to be; None: not yet told.
        self.awake: float | None = None

    def take(self, told: Told) -> None:
        known = {
            "here": self._here,
            "gone": self._gone,
            "voice": self._voice,
            "heard": self._heard,
            "seen": self._seen,
            "where": self._where,
            "room": self._with,
        }
        if takes := known.get(told["op"]):
            takes(told)

    def _here(self, told: Told) -> None:
        self._room.open(told.get("gestures", ()))
        self._company.alone()
        self.awake = None
        logger.info("her body is here")

    def _gone(self, _told: Told) -> None:
        self._space.leave()
        logger.info("her body is gone")

    def _voice(self, _told: Told) -> None:
        self._company.voice()

    def _heard(self, told: Told) -> None:
        self._hearing.clip(base64.b64decode(told["wav"]))

    def _seen(self, told: Told) -> None:
        self._space.look(base64.b64decode(told["jpeg"]), float(told["heading"]))

    def _where(self, told: Told) -> None:
        names = ("side", "metres", "seen", "walks")
        where = Where(**{name: told[name] for name in names})
        if self._space.take(where, float(told["heading"])):
            self._company.moved()

    def _with(self, told: Told) -> None:
        world, avatar = str(told["world"]), str(told["avatar"])
        if self._space.others.take(world, avatar, dict(told["people"])):
            self._company.moved()
