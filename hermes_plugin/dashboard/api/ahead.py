"""Her thoughts of today and what is ahead: posts, what she said, Hermes jobs."""

from __future__ import annotations

import json
from typing import Any

from .sources import data_rows, home

_MARKS = ("sleep_night",)
_TODAY = """
SELECT at, what, pull FROM thoughts
WHERE date(at, 'unixepoch', 'localtime') = date('now', 'localtime') ORDER BY id DESC
"""
_MEANT = """
SELECT what AS text, moment AS next_run FROM intentions
WHERE kind = 'mean' AND moment > strftime('%s', 'now') ORDER BY moment
"""
_PROMPT = 240
# As in the initiative log: any reply or reaction to it, or word from the one she
# wrote to, whenever it comes.
_INITIATIVES = """
SELECT i.kind, i.sent_at, COALESCE(m.text, '') AS text,
       COALESCE(NULLIF(g.title, ''), 'private chat') AS chat,
       i.came != '' OR EXISTS (
           SELECT 1 FROM messages r WHERE r.chat_id = i.chat_id
           AND r.role IN ('user', 'reaction')
           AND r.created_at >= i.sent_at
           AND (r.sender_id IN (i.user_id, i.chat_id)
               OR r.reply_to_message_id = i.message_id
               OR r.reply_to_message_id IN (
               SELECT own.message_id FROM messages own WHERE own.chat_id = i.chat_id
               AND own.role = 'assistant' AND own.message_id >= i.message_id
               AND own.created_at <= i.sent_at))
       ) AS answered
FROM initiatives i
LEFT JOIN messages m ON m.chat_id = i.chat_id AND m.message_id = i.message_id
     AND m.role = 'assistant'
LEFT JOIN groups g ON g.chat_id = i.chat_id
ORDER BY i.id DESC LIMIT 30
"""


def ahead() -> dict[str, Any]:
    return {
        "today": data_rows(_TODAY),
        "posts": data_rows(
            "SELECT text, wish, cron, task, next_run FROM posts "
            "WHERE done_at IS NULL ORDER BY next_run"
        ),
        "meant": data_rows(_MEANT),
        "initiatives": data_rows(_INITIATIVES),
        "unsaid": data_rows(
            "SELECT text, created_at FROM unsaid ORDER BY id DESC LIMIT 30"
        ),
        "marks": _marks(),
        "jobs": _jobs(),
    }


def _marks() -> dict[str, int]:
    marks = ", ".join("?" for _ in _MARKS)
    rows = data_rows(
        f"SELECT name, value FROM marks WHERE name IN ({marks})",  # noqa: S608 - constants only
        *_MARKS,
    )
    return {row["name"]: row["value"] for row in rows}


def _jobs() -> list[dict[str, Any]]:
    """Hermes cron jobs still waiting to run."""
    path = home() / "cron" / "jobs.json"
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    jobs = stored.get("jobs", []) if isinstance(stored, dict) else stored
    return [_job(job) for job in jobs if job.get("enabled")]


def _job(job: dict[str, Any]) -> dict[str, Any]:
    schedule = job.get("schedule") or {}
    prompt = str(job.get("prompt") or "")
    return {
        "name": job.get("name") or job.get("id"),
        "next": job.get("next_run_at"),
        "schedule": schedule.get("display") or schedule.get("kind") or "",
        "prompt": prompt[:_PROMPT],
    }
