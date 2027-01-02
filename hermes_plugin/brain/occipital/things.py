"""What stands where in a picture, out of the words about it."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from ...spinal_cord.body import Picture
from ..cortex.bearings import Spot
from .depth import FARTHEST, Point, depth, rough

_THING = re.compile(r"^\W*([^:\d]{2,60}?)\W*[:—-]\W*(\d{1,4})\D{1,3}(\d{1,4})\D*$")
_GONE = re.compile(r"^\W*([^:]{2,60}?)\W*[:—-]\W*gone\W*$", re.IGNORECASE)
_HIDDEN = re.compile(r":\s*hidden\W*$", re.IGNORECASE)
_WHOLE = 1000.0
# Named by a model that has read the picture: nobody needs more of it.
_LONGEST, _MOST = 30, 10


@dataclass(frozen=True, slots=True)
class Sighting:
    """A thing at one look: where it stands, and by how many metres she may be wrong."""

    name: str
    spot: Spot
    rough: float


@dataclass(slots=True)
class Scene:
    """A picture in words."""

    phrase: str = ""
    points: list[tuple[str, Point]] = field(default_factory=list)
    # What she asked about, and it is not there.
    gone: list[str] = field(default_factory=list)

    def placed(self, picture: Picture) -> Iterator[Sighting]:
        """Those she can tell the distance of: what is too far has only a side."""
        for name, point in self.points[:_MOST]:
            to, metres = depth(picture, point)
            if metres < FARTHEST:
                yield Sighting(name, to.ahead(metres), rough(metres, point))


def read(answer: str) -> Scene:
    scene, phrase = Scene(), []
    for line in filter(None, map(str.strip, answer.splitlines())):
        if not (_is_thing(line, scene) or _HIDDEN.search(line)):
            phrase.append(line)
    scene.phrase = " ".join(" ".join(phrase).split())
    return scene


def _is_thing(line: str, scene: Scene) -> bool:
    """One of the lines under the phrase: it goes to the scene."""
    if thing := _THING.match(line):
        scene.points.append((_name(thing[1]), _point(thing[2], thing[3])))
    elif gone := _GONE.match(line):
        scene.gone.append(_name(gone[1]))
    else:
        return False
    return True


def _name(text: str) -> str:
    return " ".join(text.split())[:_LONGEST].lower()


def _point(x: str, y: str) -> Point:
    return min(1.0, int(x) / _WHOLE), min(1.0, int(y) / _WHOLE)
