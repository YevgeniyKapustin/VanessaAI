"""Her chats as she sees them away from a talk, and whether she is busy."""

from __future__ import annotations

from ...db import Database
from ...spinal_cord.outbox import Outbox
from ...spinal_cord.reach import only_answers
from ...spinal_cord.signal import is_group
from ..hippocampus.journal import Journal

# Her own one-time cron jobs that are a whole turn of hers: one at a time.
OWN = "vanessa-own"
SLEEP = "vanessa-sleep"
# Where she only answers, every question may open a new chat.
_ANSWERED = 20


def your_chats(db: Database, journal: Journal) -> dict[int, str]:
    """Chat id: what the chat is, for her."""
    chats = {
        chat_id: f"group «{title or 'untitled'}»"
        for chat_id, title in journal.groups().items()
    }
    private = _private(db)
    chats |= {chat: about for chat, about in private.items() if not only_answers(chat)}
    answered = [chat for chat in private if only_answers(chat)][:_ANSWERED]
    return {chat: about + _unanswered(db, chat) for chat, about in chats.items()} | {
        chat: f"{private[chat]}; there you can only answer" for chat in answered
    }


def _private(db: Database) -> dict[int, str]:
    """The newest first."""
    rows = db.rows(
        # SQLite takes the name from the row with MAX(id).
        "SELECT chat_id, sender_name, MAX(id) AS last FROM messages "
        "WHERE role = 'user' GROUP BY chat_id ORDER BY last DESC"
    )
    return {
        int(chat_id): f"private chat with {name}"
        for chat_id, name, _ in rows
        if not is_group(int(chat_id))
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


def asked_of_her(session_id: str) -> bool:
    """Whether a turn of this session is work that tires: not one by herself and
    not her night, which Hermes runs as cron jobs."""
    if not session_id.startswith("cron_"):
        return True
    from cron.jobs import get_job

    # cron_<job>_<date>_<time>
    job = get_job(session_id[5:].rsplit("_", 2)[0]) or {}
    name = str(job.get("name") or "")
    return bool(name) and not name.startswith((OWN, SLEEP))


def occupied(outbox: Outbox) -> bool:
    """She answers somebody, or does something by herself, or goes over her day."""
    return outbox.answering() or away(OWN, SLEEP)


def away(*kinds: str) -> bool:
    """One of these jobs of hers is on or about to begin."""
    from cron.jobs import list_jobs

    return any(str(job.get("name", "")).startswith(kinds) for job in list_jobs())
