"""Her answers as the chat got them, for her own history.

An answer of several blocks goes out in parts (`broca/delivery.py`), and Hermes keeps
only the text it sent itself: the last block. Without the rest she forgets what
she has just told people, tells it again and copies the short ending. Hermes has
no hook to send one text and keep another, so the whole answer stays here and
takes the place of its last block in every request to her model.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Any

from ..db import Database

logger = logging.getLogger(__name__)

_KEEP = 3000

# The last block: the whole answers that ended with it, the newest last.
type _Endings = dict[str, list[str]]


class Answers:
    def __init__(self, db: Database) -> None:
        self._db = db

    def register(self, ctx: Any) -> None:
        ctx.register_middleware("llm_request", self.on_request)

    def add(self, session_id: str, kept: str, whole: str) -> None:
        """Also an answer of one block: it may read like the end of another one."""
        try:
            self._insert(session_id, kept.strip(), whole.strip())
        except Exception:
            # The chat has the answer already: an error here would send it again.
            logger.exception("the whole answer was not kept")

    def _insert(self, session_id: str, kept: str, whole: str) -> None:
        self._db.write(
            "INSERT INTO answers (session_id, kept, whole, sent_at) "
            "VALUES (?, ?, ?, ?)",
            session_id,
            kept,
            whole,
            time.time(),
        )
        self._db.write(
            "DELETE FROM answers WHERE id <= ("
            "SELECT id FROM answers ORDER BY id DESC LIMIT 1 OFFSET ?)",
            _KEEP,
        )

    def whole(self, session_id: str, kept: str) -> str:
        """The answer that has just ended with this block."""
        return _whole(kept, self._endings(session_id))

    def on_request(
        self, request: dict[str, Any], session_id: str = "", **_: Any
    ) -> dict[str, Any] | None:
        """``llm_request`` middleware: her past answers in full."""
        messages = request.get("messages")
        endings = self._endings(session_id)
        if not messages or not endings:
            return None
        # From the newest one: a compressed history has lost the oldest.
        restored = [_restored(message, endings) for message in reversed(messages)]
        return {
            "request": {**request, "messages": restored[::-1]},
            "source": "vanessa-answers",
        }

    def _endings(self, session_id: str) -> _Endings:
        rows = self._db.rows(
            "SELECT kept, whole FROM answers WHERE session_id = ? ORDER BY sent_at, id",
            session_id,
        )
        endings: _Endings = defaultdict(list)
        for kept, whole in rows:
            endings[kept].append(whole)
        return endings


def _whole(text: str, endings: _Endings) -> str:
    """Two answers may end alike: each takes its own whole text away."""
    known = endings.get(text.strip())
    return known.pop() if known else text


def _restored(message: dict[str, Any], endings: _Endings) -> dict[str, Any]:
    if message.get("role") != "assistant" or message.get("tool_calls"):
        return message
    content = message.get("content")
    if isinstance(content, str):
        return {**message, "content": _whole(content, endings)}
    if not isinstance(content, list):
        return message
    return {**message, "content": [_restored_part(part, endings) for part in content]}


def _restored_part(part: Any, endings: _Endings) -> Any:
    if not isinstance(part, dict) or not isinstance(part.get("text"), str):
        return part
    return {**part, "text": _whole(part["text"], endings)}
