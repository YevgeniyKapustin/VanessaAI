"""What she does with her body on purpose, where she has one.

Her quick look and the tool take the same moves: a reflex and a plan move the same legs.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from typing import Any

from ...spinal_cord.body import Place
from ..cortex.space import Space
from ..thalamus.turns import Turn, Turns
from .move_words import Move, known, read
from .reaching import around, up_to
from .tool_call import ToolError, in_talk

logger = logging.getLogger(__name__)

_NAME = "vanessa_body"
_LOOK = "look"
# The longest of a call of hers.
_TIMEOUT = 60.0
# After these she is in another spot.
_WALKS = ("go", "follow", "walk", "leap")
# These do not end the way she is on.
_BESIDE = ("jump", "gesture")
# What her body calls a move to the one who is there, and a walk without an aim.
_TO_THEM = {"go": "come", "face": "face", "leap": "come"}
_BLINDLY = {"walk": "go"}
_FAILED = "it did not come off"


async def _make(body: Any, space: Space, text: str, move: Move) -> str:
    """She knows what her own body did, and what has come in the way; empty: nothing."""
    failed = _FAILED
    space.begins(way=move.how not in _BESIDE)
    try:
        failed = await _do(body, space, move)
    finally:
        space.did(text, walked=move.how in _WALKS, failed=failed)
    return failed


async def _do(body: Any, space: Space, move: Move) -> str:
    if move.how == "look around":
        return await around(body)
    if move.to and not space.others.is_one(move.to):
        return await up_to(body, space, move)
    # Without an aim of its own it is to the one who is there.
    to_them = move.how in _TO_THEM and not move.more
    how = (_TO_THEM if to_them else _BLINDLY).get(move.how, move.how)
    done = await body.move(how, manner=move.manner, **move.more)
    return "" if done else _FAILED


async def at_once(
    body: Any, place: Place, space: Space, moves: tuple[str, ...]
) -> None:
    """A reflex: nobody waits for the end of it."""
    for text in moves:
        move = read(text, place)
        if move is None:
            logger.info("move %r: unknown", text[:40])
            continue
        try:
            failed = await _make(body, space, text.strip(" .`"), move)
        except Exception:
            logger.warning("her body did not move", exc_info=True)
            return
        logger.info("move %r: %s", text[:40], failed or "done")


class Moves:
    def __init__(self, turns: Turns, places: Mapping[str, Place], space: Space) -> None:
        self._turns = turns
        self._space = space
        self._places = {name: it for name, it in places.items() if it.gestures}

    def register(self, ctx: Any) -> None:
        moves = "; ".join(known(place) for place in self._places.values())
        do = f"One move a line: {moves}. `{_LOOK}`: what is before your eyes now."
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
        return await _make(body, self._space, line.strip("`"), move) or "done"
