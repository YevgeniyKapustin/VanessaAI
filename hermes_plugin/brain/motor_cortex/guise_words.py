"""What she means to do with how she is seen, and with what she sees, in words: her clothes,
her size, the words above her head, a photo."""

from __future__ import annotations

from ...spinal_cord.body import Place
from .move import Move

_TOLD = (
    "`take a photo` (or a photo of <whom or what>), `write <words>` (above your head, for "
    "the eyes alone), `grow`, `shrink`, `usual size`"
)
_THINGS = "`switch <what>` (of your avatar, on or off: {names})"
_AVATARS = "`wear <which>` (another avatar of yours: {names})"
_SIZES = {"grow": "grow", "shrink": "shrink", "usual size": "usual"}
_PHOTO = "take a photo"


def told(place: Place) -> str:
    """Only what there is."""
    parts = [
        _TOLD,
        _THINGS.format(names=", ".join(place.things)) if place.things else "",
        _AVATARS.format(names=", ".join(place.avatars)) if place.avatars else "",
    ]
    return ", ".join(filter(None, parts))


def read(text: str, place: Place) -> Move | None:
    """``text``: as she wrote it."""
    low = text.casefold()
    if low in _SIZES:
        return Move("size", more={"way": _SIZES[low]})
    if low.startswith(_PHOTO):
        of = text[len(_PHOTO) :].strip()
        return Move("photo", _bare(of.partition(" ")[2]))
    word, _, rest = text.partition(" ")
    if word.casefold() == "write" and rest:
        return Move("write", more={"text": _bare(rest)})
    names = {"switch": place.things, "wear": place.avatars}.get(word.casefold(), ())
    name = _one(names, _bare(rest))
    return Move(word.casefold(), more={"name": name}) if name else None


def _bare(name: str) -> str:
    return name.strip("<>\"'«»` ")


def _one(names: tuple[str, ...], called: str) -> str:
    """She may say only a part of a long name."""
    low = called.casefold()
    same = (name for name in names if name.casefold() == low)
    alike = (name for name in names if low and low in name.casefold())
    return next(same, None) or next(alike, "")
