"""Her chats as she sees them away from a talk, and whether she is busy."""

from __future__ import annotations

from ...db import Database
from ...hippocampus.journal import Journal
from ...spinal_cord.api_chat.ids import FIRST_IN_APP, recent_app_chats
from ...spinal_cord.outbox import Outbox

# Her own one-time cron jobs that are a whole turn of hers: one at a time.
FREE_TIME = "vanessa-free-time"
_SLEEP = "vanessa-sleep"
# An app may open a new chat for every question.
_APP_CHATS = 20


def your_chats(db: Database, journal: Journal) -> dict[int, str]:
    """Chat id: what the chat is, for her."""
    chats = {
        chat_id: f"group «{title or 'untitled'}»"
        for chat_id, title in journal.groups().items()
    }
    rows = db.rows(
        # SQLite takes the name from the row with MAX(id).
        "SELECT chat_id, sender_name, MAX(id) FROM messages WHERE chat_id > 0 "
        "AND chat_id < ? AND role = 'user' GROUP BY chat_id",
        FIRST_IN_APP,
    )
    chats |= {chat_id: f"private chat with {name}" for chat_id, name, _ in rows}
    return {
        chat_id: about + _unanswered(db, chat_id) for chat_id, about in chats.items()
    } | {
        chat_id: f"chat with {name} in an app; there you can only answer"
        for chat_id, name in recent_app_chats(db, _APP_CHATS).items()
    }


def _unanswered(db: Database, chat_id: int) -> str:
    """Her last messages there that nobody has written after, as she sees it."""
    rows = db.rows(
        "SELECT COUNT(*) FROM messages WHERE chat_id = ? AND role = 'assistant' "
        "AND id > COALESCE((SELECT MAX(id) FROM messages "
        "WHERE chat_id = ? AND role = 'user'), 0)",
        chat_id,
        chat_id,
    )
    count = int(rows[0][0] or 0)
    if not count:
        return ""
    return f"; your last {count} messages there, nobody has written since"


def occupied(outbox: Outbox) -> bool:
    """She answers somebody, or her free time or sleep is on or about to begin."""
    return outbox.answering() or away(FREE_TIME, _SLEEP)


def away(*kinds: str) -> bool:
    """One of these jobs of hers is on or about to begin."""
    from cron.jobs import list_jobs

    return any(str(job.get("name", "")).startswith(kinds) for job in list_jobs())
