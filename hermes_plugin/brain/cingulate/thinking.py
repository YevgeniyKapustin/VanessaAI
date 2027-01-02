"""What is on her mind when nobody asks anything of her.

Awake and with nothing going on, a thought comes by itself. Its first moment is one
short call with no tools. Most thoughts pass; one that pulls her becomes her turn.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any

from ...core.side_lines import take_line
from ...db import Database
from ...spinal_cord.outbox import Outbox
from ...spinal_cord.signal import Signal
from ..brainstem.tone import Tone
from ..broca.unsaid import Unsaid
from ..cortex.inside import Inside
from ..hypothalamus import boredom
from ..prefrontal.identity import identity
from .back import Back
from .chats import occupied
from .own_turn import OwnTurn
from .piece import Piece
from .wandering import Wandering

logger = logging.getLogger(__name__)

_RULES = Path(__file__).with_name("thought.md").read_text(encoding="utf-8").strip()
# When she was last busy with anything.
_BUSY = "own_busy"
_TIMEOUT = 30.0
_LENGTH = 300
# So many of her last thoughts are before her at the next one.
_LATELY = 5
# After a call that failed or said nothing of use nothing comes for so long.
_RETRY = 900


class Thinking:
    def __init__(
        self,
        db: Database,
        outbox: Outbox,
        unsaid: Unsaid,
        inside: Inside,
        wandering: Wandering,
        own: OwnTurn,
        back: Back,
        llm: Any,
    ) -> None:
        self._db = db
        self._outbox = outbox
        self._unsaid = unsaid
        self._inside = inside
        self._wandering = wandering
        self._own = own
        self._back = back
        self._llm = llm
        self._beat = time.time()
        self._failed = 0.0

    async def tick(self) -> None:
        await self._unsaid.send()
        now = time.time()
        # A machine that was off does not owe her the thoughts of that time.
        beat, self._beat = min(300.0, max(0.0, now - self._beat)), now
        if occupied(self._outbox):
            self._db.set_mark(_BUSY, int(now))
        elif self._comes(now, beat):
            await self._think(now)

    def _comes(self, now: float, beat: float) -> bool:
        rhythm = self._inside.tiredness.rhythm
        state = rhythm.state(now)
        if state.asleep or now - self._failed < _RETRY:
            return False
        # What she did is felt at once, whatever else.
        if self._inside.mind.due(now) or self._inside.stream.unfelt():
            return True
        stream = self._inside.stream
        sql = "SELECT MAX(created_at) FROM messages WHERE role = 'assistant'"
        did = max(self._db.mark(_BUSY) or 0, self._db.rows(sql)[0][0] or 0, state.woke)
        since = now - max(did, stream.last())
        alertness = rhythm.alertness(state, now)
        if self._inside.mind.doing(0):
            return boredom.at_it(since, alertness, beat)
        idle = now - max(did, stream.last_followed())
        return boredom.comes(since, idle, alertness, beat)

    async def _think(self, now: float) -> None:
        """A call that failed leaves nothing, not even the moment of what was ripe."""
        tone = self._inside.tone()
        done, pieces = self._pieces(now, tone)
        messages = [
            {"role": "system", "content": f"{identity()}\n\n{_RULES}"},
            {"role": "user", "content": self._before_eyes(pieces, now, tone)},
        ]
        try:
            result = await self._llm.acomplete(
                messages, timeout=_TIMEOUT, purpose="thought"
            )
        except Exception:
            logger.warning("no thought: the model did not answer", exc_info=True)
            self._failed = now
            return
        rest, thought = take_line((result.text or "").strip(), "THOUGHT", _LENGTH)
        if not thought:
            self._failed = now
            return
        # What it stirs is of nobody: her own.
        own = Signal(
            chat_id=0,
            private=True,
            sender_id=0,
            sender_name="by yourself",
            text=thought,
        )
        rest, _ = self._inside.stir(own, rest)
        _, pull = take_line(rest, "PULLS", _LENGTH)
        if done:
            self._inside.stream.felt(done)
            # Only felt: a pull from it would start turn after turn with no rest.
            pull = ""
        self._follow(thought, pull, pieces, now)

    def _pieces(self, now: float, tone: Tone) -> tuple[int, list[Piece]]:
        """What she has just done comes alone, with its number, and so does what she
        has promised. Else she wanders."""
        unfelt = self._inside.stream.unfelt()
        if unfelt is None:
            promised = self._wandering.promised(now)
            return 0, [promised] if promised else self._wandering.drawn(now, tone)
        number, pull, came = unfelt
        came = came or "it came to nothing"
        text = f"you went after what pulled you: {pull}. What came of it: {came}"
        return number, [Piece(1.0, escape(text, quote=False))]

    def _follow(self, thought: str, pull: str, pieces: list[Piece], now: float) -> None:
        self._inside.stream.add(thought, pull)
        logger.info("thought: %s", "pulls her" if pull else "passes")
        if pull and not self._goes_back(thought, pull, pieces):
            missed = tuple(piece for piece in pieces if piece.chat)
            self._own.start(thought, pull, self._wandering.at_it(), now, missed)
            return
        # It came to her mind, as it was to.
        self._inside.mind.came_up(piece.number for piece in pieces if piece.number)

    def _goes_back(self, thought: str, pull: str, pieces: list[Piece]) -> bool:
        """What she means to do in a chat is done in that talk."""
        if len(pieces) != 1 or not (pieces[0].number and pieces[0].at):
            return False
        return self._back.start(pieces[0].at, thought, pull)

    def _before_eyes(self, pieces: list[Piece], now: float, tone: Tone) -> str:
        came = "\n".join(f"- {piece.text}" for piece in pieces)
        local = datetime.fromtimestamp(now, self._inside.zone)
        parts = (
            f"<now>{local:%Y-%m-%d %H:%M, %A}</now>",
            self._inside.day(now, tone),
            self._inside.on_mind(),
            self._inside.feelings.shown(0),
            self._inside.outcomes.shown(0),
            self._inside.stream.shown(_LATELY),
            f"<came_to_mind>\n{came}\n</came_to_mind>" if came else "",
        )
        return "\n".join(filter(None, parts))
