"""Her chats as she sees them away from a talk, and whether she is busy."""

from __future__ import annotations

from ..db import Database
from ..journal import Journal

# Her own one-time cron jobs that are a whole turn of hers: one at a time.
_HER_TIME = ("vanessa-free-time", "vanessa-sleep")


def your_chats(db: Database, journal: Journal) -> dict[int, str]:
    """Chat id: what the chat is, for her."""
    chats = {
        chat_id: f"group «{title or 'без названия'}»"
        for chat_id, title in journal.groups().items()
    }
    rows = db.rows(
        # SQLite takes the name from the row with MAX(id).
        "SELECT chat_id, sender_name, MAX(id) FROM messages WHERE chat_id > 0 "
        "AND role = 'user' GROUP BY chat_id"
    )
    chats |= {chat_id: f"private chat with {name}" for chat_id, name, _ in rows}
    return chats


def occupied() -> bool:
    """A free time or a sleep of hers is on or about to begin."""
    from cron.jobs import list_jobs

    return any(str(job.get("name", "")).startswith(_HER_TIME) for job in list_jobs())
