"""What she makes of one picture: who is before her, which of them is her friend, how far
they are and how her own head is held."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from PIL import Image

from vrchat.balance import Stand
from vrchat.depth import Depth, Far
from vrchat.figures import Figure, Figures
from vrchat.people import SIGHT, Person, named
from vrchat.range import Seen, face

# It is still they, with no name in sight, so near to where she had them a moment ago: in
# degrees, and so many times nearer or farther.
_STILL, _TIMES = 20.0, 1.7
# A name hangs over somebody within so many degrees aside. With nobody under it, it is no
# smaller than this, of the height of the picture.
_UNDER, _LARGE = 8.0, 0.05
# So many names she looks at closer, when she sees nobody under them.
_CLOSER = 3
# What shows less of itself than so many metres is a small picture on a wall. And so far
# over her sight a name begins to be cut off.
_SMALL, _CUT = 0.6, 2.0
# Who takes less of the height of the picture is far off, and is taken to be so tall.
_AFAR, _TALL = 0.25, 1.5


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
        whom = _people(self._figures.see(picture), far, picture)
        names = named(picture)
        name, friend = _owned(names, whom)
        if friend is None:
            closer = self._closer(picture, names[:_CLOSER])
            name, friend = _owned(names, _people(closer, far, picture))
        large = (one for one in names if one.size > _LARGE)
        return replace(
            view,
            friend=replace(name, metres=friend.metres) if name and friend else None,
            maybe=None if name else next(large, None),
            others=[one for one in whom if one is not friend],
            up=far.up if far else None,
        )

    def _closer(self, picture: Image.Image, names: list[Person]) -> list[Figure]:
        wide = picture.width / picture.height
        return [
            figure
            for name in names
            for figure in self._figures.closer(
                picture, 0.5 + _off(name.side) / wide, 0.5 - _off(name.above)
            )
        ]


def _person(figure: Figure, far: Far | None, wide: float) -> Person:
    """As if their name hung where it hangs over others: her head goes by that."""
    metres = _metres(figure, far)
    above = _angle(0.5 - figure.face) + (face(metres) if metres else 0.0)
    return Person(_angle((figure.middle - 0.5) * wide), 0.0, above, metres)


def _metres(figure: Figure, far: Far | None) -> float | None:
    """Somebody far off is too small for the model of distance: then by how tall they look,
    as one guesses a friend's distance."""
    share = figure.bottom - figure.top
    if share < _AFAR:
        return _TALL / (2 * math.tan(math.radians(SIGHT / 2)) * share)
    return far.to(figure) if far else None


def _people(
    figures: list[Figure], far: Far | None, picture: Image.Image
) -> list[Person]:
    """Without the small pictures on the walls."""
    wide = picture.width / picture.height
    real = (one for one in figures if not far or far.height(one) > _SMALL)
    return [_person(one, far, wide) for one in real]


def _owned(
    names: list[Person], whom: list[Person]
) -> tuple[Person | None, Person | None]:
    """The nearest name that hangs over somebody, and them."""
    pairs = ((name, _under(name, whom)) for name in names)
    return next((pair for pair in pairs if pair[1]), (None, None))


def _under(name: Person, whom: list[Person]) -> Person | None:
    """Whose name it is."""
    near = [one for one in whom if abs(one.side - name.side) < _UNDER]
    return min(near, key=lambda one: abs(one.side - name.side), default=None)


def _angle(off: float) -> float:
    """Of a spot so far off the middle, in heights of the picture."""
    return math.degrees(math.atan(2 * off * math.tan(math.radians(SIGHT / 2))))


def _off(degrees: float) -> float:
    """The other way round: heights of the picture from its middle."""
    return math.tan(math.radians(degrees)) / (2 * math.tan(math.radians(SIGHT / 2)))
