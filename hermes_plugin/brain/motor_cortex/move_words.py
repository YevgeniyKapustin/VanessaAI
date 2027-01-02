"""What she means her body to do, in words: where to and in what manner.

How that is done, the steps, the turns and what is in the way, is no business of hers, as
it is none of a person: her body does it by itself.
"""

from __future__ import annotations

from collections.abc import Callable

from ...spinal_cord.body import Place
from .guise_words import read as read_guise
from .guise_words import told as told_guise
from .move import Move

_TOLD = (
    "`go to <whom or what>`, `turn to <whom or what>`, `follow` (the one who is there "
    "with you), `stay` (no more), `look around`, `step back` (or forward, left, right), "
    "`turn left` (or right, around), `jump`, `jump over <what>` (or onto), {gestures}{poses}, {guise}. "
    "Name a thing as you saw it; your body finds the way itself. In what manner may "
    "stand at the end: `slowly`, `running`, `jumping`"
)
_POSES = ", {names} (you stay so till you go somewhere or get up)"
_MANNERS = {
    "slowly": "slowly",
    "running": "running",
    "fast": "running",
    "quickly": "running",
    "jumping": "jumping",
    "hopping": "jumping",
}
_WAYS = ("forward", "back", "left", "right")
# In degrees to the right.
_TURNS = {"left": -90.0, "right": 90.0, "around": 180.0, "back": 180.0}
# So many seconds.
_STEP, _WALK = 0.5, 1.5


def known(place: Place) -> str:
    """The moves of her body there, in words; empty where she has none."""
    if not place.gestures:
        return ""
    poses = _POSES.format(names=_named(place.poses)) if place.poses else ""
    gestures = _named(place.gestures)
    return _TOLD.format(gestures=gestures, poses=poses, guise=told_guise(place))


def _named(names: tuple[str, ...]) -> str:
    return ", ".join(f"`{name}`" for name in names)


def read(text: str, place: Place) -> Move | None:
    """None for what this body does not know."""
    text = text.strip(" .`")
    if guise := read_guise(text, place):
        return guise
    words = text.lower().split()
    manner = _MANNERS.get(words[-1], "") if len(words) > 1 else ""
    words = (words[:-1] if manner else words) or [""]
    if shown := _shown(" ".join(words), place):
        return shown
    word, *rest = words
    if word in _VERBS:
        return _VERBS[word](rest, manner)
    return _shown(word, place) or _begun(word, place)


def _shown(name: str, place: Place) -> Move | None:
    for how, names in (("gesture", place.gestures), ("pose", place.poses)):
        if name in names:
            return Move(how, more={"name": name})
    return None


def _begun(word: str, place: Place) -> Move | None:
    """``sit`` alone, or ``sit on the sofa``: the first pose of that kind."""
    first = (name for name in place.poses if name.split()[0] == word)
    return _shown(next(first, ""), place)


def _go(rest: list[str], manner: str) -> Move | None:
    """``go to the door``, ``go forward``; ``come`` alone is to the one who is there."""
    if rest and rest[-1] in _WAYS:
        return _walk(rest[-1], _WALK, manner)
    return Move("go", _what(rest), manner)


def _step(rest: list[str], manner: str) -> Move | None:
    return _walk(rest[-1], _STEP, manner) if rest and rest[-1] in _WAYS else None


def _walk(way: str, seconds: float, manner: str) -> Move:
    return Move("walk", manner=manner, more={"way": way, "seconds": seconds})


def _turn(rest: list[str], manner: str) -> Move | None:
    if rest and rest[-1] in _TURNS:
        return Move("turn", more={"degrees": _TURNS[rest[-1]]})
    return Move("face", _what(rest), manner)


def _look(rest: list[str], manner: str) -> Move | None:
    return Move("look around") if rest == ["around"] else _turn(rest, manner)


def _jump(rest: list[str], manner: str) -> Move:
    if rest and rest[-1] in _WAYS:
        return Move("leap", more={"way": rest[-1]})
    return Move("leap", _what(rest), manner) if rest else Move("jump")


def _what(rest: list[str]) -> str:
    """Without the small words before it."""
    while rest and rest[0] in _SMALL:
        rest = rest[1:]
    return " ".join(rest).strip("<>\"'«»")


_SMALL = ("here", "back", "up", "over", "onto", "on", "to", "at", "the", "towards")
_VERBS: dict[str, Callable[[list[str], str], Move | None]] = {
    "go": _go,
    "come": _go,
    "walk": _go,
    "run": lambda rest, manner: _go(rest, manner or "running"),
    "step": _step,
    "turn": _turn,
    "face": _turn,
    "look": _look,
    "jump": _jump,
    "follow": lambda _rest, manner: Move("follow", manner=manner),
    "stay": lambda _rest, _manner: Move("stay"),
}
