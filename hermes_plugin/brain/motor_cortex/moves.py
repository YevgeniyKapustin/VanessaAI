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
from ..cortex.space import Space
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
_LED = ("come", "face", "follow", "stay")
# After these she is in another spot.
_WALKS = ("come", "follow", "go")
_MOVES = (
    "`come` (up to the one who is there with you), `face` (you turn to them, wherever "
    "they are), `follow` (you keep by their side), "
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


async def _make(body: Any, space: Space, text: str, move: Move) -> bool:
    """She knows what her own body did, and what it has come to."""
    space.begins()
    done = False
    try:
        done = await body.move(**move)
    finally:
        space.did(text, walked=move["how"] in _WALKS, done=done)
    return done


async def at_once(
    body: Any, place: Place, space: Space, moves: tuple[str, ...]
) -> None:
    """A reflex: nobody waits for the end of it."""
    for text in moves:
        move = read(text, place)
        try:
            done = bool(move) and await _make(body, space, text.strip(" .`"), move)
        except Exception:
            logger.warning("her body did not move", exc_info=True)
            return
        logger.info("move %r: %s", text[:40], "done" if done else "not done")


class Moves:
    def __init__(self, turns: Turns, places: Mapping[str, Place], space: Space) -> None:
        self._turns = turns
        self._space = space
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
        doing = asyncio.run_coroutine_threadsafe(
            self._all(turn, place, lines), turn.loop
        )
        try:
            return doing.result(_TIMEOUT)
        except TimeoutError as error:
            doing.cancel()
            raise ToolError("your body did not finish") from error

    async def _all(self, turn: Turn, place: Place, lines: list[str]) -> dict[str, str]:
        """With what they have come to: where she is now and what she sees."""
        lines = [line.strip() for line in lines if line.strip()]
        done = {line: await self._one(turn.body, place, line) for line in lines}
        return {**done, "now": self._space.shown()}

    async def _one(self, body: Any, place: Place, line: str) -> str:
        if line.lower() == _LOOK:
            return "done" if await body.look() else "your eyes show nothing"
        move = read(line, place)
        if move is None:
            return "your body does not know this"
        done = await _make(body, self._space, line.strip("`"), move)
        return "done" if done else "your body could not"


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
