"""What she means her body to do, in words: where to and in what manner.

How that is done, the steps, the turns and what is in the way, is no business of hers, as
it is none of a person: her body does it by itself.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ...spinal_cord.body import Place

_TOLD = (
    "`go to <whom or what>`, `turn to <whom or what>`, `follow` (the one who is there "
    "with you), `stay` (no more), `look around`, `step back` (or forward, left, right), "
    "`turn left` (or right, around), `jump`, `jump over <what>` (or onto), {gestures}. "
    "Name a thing as you saw it; your body finds the way itself. In what manner may "
    "stand at the end: `slowly`, `running`, `jumping`"
)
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


@dataclass(frozen=True, slots=True)
class Move:
    # How her body calls it.
    how: str
    # Whom or what it is to.
    to: str = ""
    manner: str = ""
    more: dict[str, Any] = field(default_factory=dict)


def known(place: Place) -> str:
    """The moves of her body there, in words; empty where she has none."""
    gestures = ", ".join(f"`{name}`" for name in place.gestures)
    return _TOLD.format(gestures=gestures) if gestures else ""


def read(text: str, place: Place) -> Move | None:
    """None for what this body does not know."""
    words = text.lower().strip(" .`").split()
    manner = _MANNERS.get(words[-1], "") if len(words) > 1 else ""
    word, *rest = (words[:-1] if manner else words) or [""]
    if word in _VERBS:
        return _VERBS[word](rest, manner)
    return Move("gesture", more={"name": word}) if word in place.gestures else None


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
