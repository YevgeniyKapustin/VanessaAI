"""Her own words of the last day come back to her wandering mind.

So a person goes over what they have said, the more in a low mood, and may see what
was wrong in it when nobody writes.
"""

from __future__ import annotations

import random
from datetime import tzinfo

from ...db import Database
from ..brainstem.tone import Tone
from ..hippocampus.gist import cut
from ..hippocampus.journal import Journal
from ..hippocampus.old_talk import surrounding
from ..temporal.elsewhere import opening
from ..temporal.lines import line
from .piece import Piece

_DAY = 86400
# Lines on either side of her last one, and of each so much.
_AROUND, _LENGTH = 2, 250


def own_words(
    db: Database, journal: Journal, zone: tzinfo, now: float, tone: Tone
) -> Piece | None:
    """The talk around her last words in one of her chats."""
    rows = db.rows(
        "SELECT chat_id, MAX(id) FROM messages WHERE role = 'assistant' "
        "AND created_at > ? GROUP BY chat_id",
        now - _DAY,
    )
    if not rows:
        return None
    chat_id, row_id = random.choice(rows)  # noqa: S311
    talk = [message for _, message in surrounding(db, chat_id, row_id, _AROUND)]
    head = opening(chat_id, journal.groups(), talk)
    lines = (line(cut(message, _LENGTH), zone) for message in talk)
    text = "\n".join(("your own words come back to you:", head, *lines, "</chat>"))
    return Piece(1 - 0.5 * tone.mood, text)
