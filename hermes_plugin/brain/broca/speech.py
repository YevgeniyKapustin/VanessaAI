"""Her words: what she wants to say becomes what the chat reads.

A person first knows what to say, and the words come after it, in another part of the
brain. So her cortex ends with the point alone, and this short call of the same model,
with no tools and no sight of the work, says it the way she talks in this chat.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ...spinal_cord.attach import lost
from ...spinal_cord.body import NOWHERE
from ...spinal_cord.reach import is_heard
from ...spinal_cord.signal import Signal, is_group
from ..cortex.inside import Inside
from ..motor_cortex.abilities import gestures
from ..motor_cortex.stickers import Stickers
from ..prefrontal.identity import identity
from ..prefrontal.thought import Thought, read
from ..temporal.lines import clean, quote, who
from ..temporal.talk import Talk, shown
from .files import handed, without_handed
from .reply import BROKEN, SILENT, meant, parse

logger = logging.getLogger(__name__)

_TIMEOUT = 30.0
_DIR = Path(__file__).parent
_RULES, _WRITTEN, _ALOUD = (
    _DIR / name for name in ("speech.md", "written.md", "aloud.md")
)
_FIRST = "Nobody has just written to you: you write first, one short message."


class Speech:
    def __init__(
        self, llm: Any, talk: Talk, inside: Inside, stickers: Stickers
    ) -> None:
        self._llm = llm
        self._talk = talk
        self._inside = inside
        self._stickers = stickers

    def of(self, thought: Thought, messages: Sequence[Signal]) -> str:
        """The words of an answer. The thought itself never takes their place."""
        point = meant(thought.point)
        if not point:
            return SILENT
        words = self.answer(point, messages)
        if words is None:
            # With no thought in it the text is words already, hers or of Hermes.
            return point if thought.bare else BROKEN
        return words

    def answer(self, point: str, messages: Sequence[Signal]) -> str | None:
        """To those who wrote, with her gestures. None: no words came."""
        place = messages[-1].place if messages else NOWHERE
        there = gestures(place, self._stickers.tags())
        chat_id = _chat(messages)
        return self._say(point, _manner(chat_id, there), chat_id, messages)

    def aloud(self, point: str, messages: Sequence[Signal]) -> str | None:
        """For a voice note."""
        return self._say(point, _read(_ALOUD), _chat(messages), messages)

    def message(self, text: str, chat_id: int, messages: Sequence[Signal] = ()) -> str:
        """For a tool that writes to a chat. ValueError says why there is nothing."""
        # Her thought belongs to the answer alone, but it may slip in here.
        point = meant(read(text).point)
        if not point:
            raise ValueError("text is empty")
        if missing := lost(point):
            raise ValueError(f"nothing sent, cannot attach {', '.join(missing)}")
        words = self._say(point, _manner(chat_id), chat_id, messages)
        if not (text := parse(words or "").text):
            raise ValueError("nothing sent: no words came, try again")
        return text

    def _say(
        self, point: str, manner: str, chat_id: int, messages: Sequence[Signal]
    ) -> str | None:
        plain, beside = handed(point)
        if not plain:
            return beside
        try:
            result = self._llm.complete(
                [
                    {"role": "system", "content": identity(_RULES, manner=manner)},
                    {"role": "user", "content": self._heard(plain, chat_id, messages)},
                ],
                timeout=_TIMEOUT,
                purpose="speech",
            )
        except Exception:
            logger.warning("no words came", exc_info=True)
            return None
        words = without_handed(result.text or "")
        return "\n".join(filter(None, (words, beside))) if words else None

    def _heard(self, point: str, chat_id: int, messages: Sequence[Signal]) -> str:
        kind = "group" if is_group(chat_id) else "private"
        log = shown(self._talk.recent(chat_id, ()), self._inside.zone)
        parts = (
            *self._inside.in_voice(chat_id),
            f'<chat_log type="{kind}">\n{log}\n</chat_log>',
            *(map(_answered, messages) if messages else (_FIRST,)),
            f"<you_mean>\n{point}\n</you_mean>\nYour words:",
        )
        return "\n".join(filter(None, parts))


def _chat(messages: Sequence[Signal]) -> int:
    return messages[-1].chat_id if messages else 0


def _manner(chat_id: int, body: str = "") -> str:
    return _read(_ALOUD if is_heard(chat_id) else _WRITTEN, body)


def _read(path: Path, body: str = "") -> str:
    """``body``: what her body can do there beside the words."""
    return path.read_text(encoding="utf-8").strip().replace("{gestures}", body).strip()


def _answered(message: Signal) -> str:
    sender = who(message.sender_name, message.sender_id, default="?")
    replied = quote(
        message.reply_to_sender_name, message.reply_to_text, message.reply_to_sender_id
    )
    return f"<you_answer {sender}>{replied}{clean(message.text)}</you_answer>"
