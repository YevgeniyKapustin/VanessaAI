"""Her eyes are open all the time: every quarter of a second she sees anew who is before
her, how far they are and how her own head is held, also while she does something else."""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field, replace

from PIL import Image

from vrchat.balance import Stand, around
from vrchat.depth import Depth, Far
from vrchat.figures import Figure, Figures
from vrchat.people import SIGHT, Person, named
from vrchat.range import Seen, face

logger = logging.getLogger(__name__)

_BEAT = 0.25
# Turned by more than so many degrees while the picture was taken: it is of no side.
_STEADY = 4.0
# It is still they, with no name in sight, so near to where she had them a moment ago: in
# degrees, and so many times nearer or farther.
_STILL, _TIMES = 20.0, 1.7
# A name hangs over somebody within so many degrees aside. With nobody under it, it is no
# smaller than this, of the height of the picture.
_UNDER, _LARGE = 8.0, 0.03
# What shows less of itself than so many metres is a small picture on a wall. And so far
# over her sight a name begins to be cut off.
_SMALL, _CUT = 0.6, 2.0


@dataclass(frozen=True)
class View:
    # How she stood then, and whether she stood so still that it has a side.
    stand: Stand
    steady: bool = True
    # A friend, by the name above them.
    friend: Person | None = None
    # A name and nobody under it that she makes out: a friend in an odd avatar, or a poster.
    maybe: Person | None = None
    # Everybody else she sees.
    others: list[Person] = field(default_factory=list)
    # Degrees her head is up; None: she does not see it.
    up: float | None = None

    @property
    def unsure(self) -> Person | None:
        """The nearest one whose name must be above her sight: she has to look up."""
        high = (one for one in self.others if one.above > SIGHT / 2 - _CUT)
        near = (one for one in high if one.metres)
        return min(near, key=lambda one: one.metres, default=None)

    def nearest(self, there: Seen) -> Person | None:
        """Whom she had there a moment ago. They come close, or something hides their name:
        it is no other for that."""
        near = [
            one
            for one in self.others
            if one.metres
            and abs(one.side - there.side) < _STILL
            and 1 / _TIMES < one.metres / there.metres < _TIMES
        ]
        return min(near, key=lambda one: abs(one.side - there.side), default=None)


class Sight:
    """What she makes of one picture."""

    def __init__(self) -> None:
        self._figures = Figures()
        self._depth = Depth()

    def see(self, picture: Image.Image, height: float | None, view: View) -> View:
        far = self._depth.see(picture, height)
        whom = [
            _person(one, far, picture.width / picture.height)
            for one in self._figures.see(picture)
            if not far or far.height(one) > _SMALL
        ]
        names = named(picture)
        owned = [(name, under) for name in names if (under := _under(name, whom))]
        name, friend = owned[0] if owned else (None, None)
        large = (one for one in names if one.size > _LARGE)
        return replace(
            view,
            friend=replace(name, metres=friend.metres) if name and friend else None,
            maybe=None if name else next(large, None),
            others=[one for one in whom if one is not friend],
            up=far.up if far else None,
        )


class Watch:
    def __init__(
        self,
        sight: Sight,
        picture: Callable[[], Image.Image | None],
        stands: Callable[[], Stand],
        height: Callable[[], float | None],
    ) -> None:
        """``height``: of her eyes above the floor; None: she sits or lies."""
        self._sight = sight
        self._picture = picture
        self._stands = stands
        self._height = height
        self._asked = asyncio.Event()
        self._waiting: list[asyncio.Future[View]] = []

    async def live(self, takes: Callable[[View], object]) -> None:
        """``takes``: a view nobody has asked for."""
        while True:
            await self._once(takes)
            with suppress(TimeoutError):
                await asyncio.wait_for(self._asked.wait(), _BEAT)

    async def _once(self, takes: Callable[[View], object]) -> None:
        waiting, self._waiting = self._waiting, []
        self._asked.clear()
        view = await asyncio.to_thread(self._look)
        for one in waiting:
            if not one.done():
                one.set_result(view)
        if not waiting and view.steady:
            takes(view)

    async def fresh(self) -> View:
        """What is before her from now on, not a moment ago."""
        view = asyncio.get_running_loop().create_future()
        self._waiting.append(view)
        self._asked.set()
        return await view

    def _look(self) -> View:
        before = self._stands()
        picture = self._picture()
        view = View(
            before, abs(around(self._stands().heading - before.heading)) < _STEADY
        )
        if picture is None:
            return view
        try:
            return self._sight.see(picture, self._height(), view)
        except Exception:
            logger.warning("she did not make out what is before her", exc_info=True)
            return view


def _person(figure: Figure, far: Far | None, wide: float) -> Person:
    """As if their name hung where it hangs over others: her head goes by that."""
    metres = far.to(figure) if far else None
    above = _angle(0.5 - figure.face) + (face(metres) if metres else 0.0)
    return Person(_angle((figure.middle - 0.5) * wide), 0.0, above, metres)


def _under(name: Person, whom: list[Person]) -> Person | None:
    """Whose name it is."""
    near = [one for one in whom if abs(one.side - name.side) < _UNDER]
    return min(near, key=lambda one: abs(one.side - name.side), default=None)


def _angle(off: float) -> float:
    """Of a spot so far off the middle, in heights of the picture."""
    return math.degrees(math.atan(2 * off * math.tan(math.radians(SIGHT / 2))))
