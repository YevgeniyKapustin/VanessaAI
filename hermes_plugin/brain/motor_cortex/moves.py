"""What she does with her body on purpose, where she has one.

One move is a few words, the same in her quick look and in the tool: a reflex and a plan
move the same legs.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from typing import Any

from ...spinal_cord.body import Place
from ..thalamus.turns import Turn, Turns
from .tool_call import ToolError, in_talk

logger = logging.getLogger(__name__)

_NAME = "vanessa_body"
_LOOK = "look"
# The longest of a call of hers.
_TIMEOUT = 60.0
# A walk in seconds: when she does not say, and at most.
_STEPS, _FAR = 1.0, 10.0
_WAYS = ("forward", "back", "left", "right")
# Her eyes lead these, and need no numbers.
_LED = ("come", "follow", "stay")
_MOVES = (
    "`come` (up to the one who is there with you), `follow` (you keep by their side), "
    "`stay` (no more), `go forward 2` (or back, left, right; the number is seconds), "
    "`turn 90` (degrees to the right, below zero to the left), `jump`, {gestures}"
)

type Move = dict[str, Any]


def known(place: Place) -> str:
    """The moves of her body there, in words; empty where she has none."""
    gestures = ", ".join(f"`{name}`" for name in place.gestures)
    return _MOVES.format(gestures=gestures) if gestures else ""


def read(text: str, place: Place) -> Move | None:
    """None for what this body does not know."""
    word, *rest = text.lower().strip(" .`").split() or [""]
    if word == "go":
        return _walk(rest)
    if word == "turn":
        degrees = _number(rest, 180.0)
        return {"how": "turn", "degrees": max(-180.0, min(180.0, degrees))}
    if word == "jump" or word in _LED:
        return {"how": word}
    return {"how": "gesture", "name": word} if word in place.gestures else None


async def at_once(body: Any, place: Place, moves: tuple[str, ...]) -> None:
    """A reflex: nobody waits for the end of it."""
    for text in moves:
        move = read(text, place)
        try:
            done = bool(move) and await body.move(**move)
        except Exception:
            logger.warning("her body did not move", exc_info=True)
            return
        logger.info("move %r: %s", text[:40], "done" if done else "not done")


class Moves:
    def __init__(self, turns: Turns, places: Mapping[str, Place]) -> None:
        self._turns = turns
        self._places = {name: it for name, it in places.items() if it.gestures}

    def register(self, ctx: Any) -> None:
        moves = "; ".join(known(place) for place in self._places.values())
        do = f"One move a line: {moves}, `{_LOOK}`: what is before your eyes now."
        ctx.register_tool(
            name=_NAME,
            toolset=_NAME,
            schema={
                "name": _NAME,
                "description": "Your own body in the place where you are.",
                "parameters": {
                    "type": "object",
                    "properties": {"do": {"type": "string", "description": do}},
                    "required": ["do"],
                },
            },
            handler=in_talk(self._on_call, self._turns.current),
            default_platforms=tuple(self._places),
        )

    def _on_call(self, turn: Turn, args: dict[str, Any]) -> Any:
        place = turn.message.place
        lines = str(args.get("do") or "").splitlines()
        if not place.gestures or not any(lines):
            raise ToolError("nothing to move")
        doing = asyncio.run_coroutine_threadsafe(_all(turn, place, lines), turn.loop)
        try:
            return doing.result(_TIMEOUT)
        except TimeoutError as error:
            doing.cancel()
            raise ToolError("your body did not finish") from error


async def _all(turn: Turn, place: Place, lines: list[str]) -> dict[str, str]:
    return {line: await _one(turn.body, place, line) for line in lines if line.strip()}


async def _one(body: Any, place: Place, line: str) -> str:
    if line.strip().lower() == _LOOK:
        return await body.look() or "your eyes show nothing"
    move = read(line, place)
    if move is None:
        return "your body does not know this"
    return "done" if await body.move(**move) else "your body could not"


def _walk(rest: list[str]) -> Move | None:
    if not rest or rest[0] not in _WAYS:
        return None
    seconds = min(_FAR, max(0.1, _number(rest[1:], _STEPS)))
    return {"how": "go", "way": rest[0], "seconds": seconds}


def _number(words: list[str], default: float) -> float:
    try:
        return float(words[0])
    except (IndexError, ValueError):
        return default
