"""Scheduled posts of a chat: rules of time and their storage."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, tzinfo
from itertools import pairwise

from ..db import Database
from .cron import next_run_utc, parse_cron

_MAX_PER_CHAT = 20
_MIN_INTERVAL = timedelta(minutes=30)
_MAX_AHEAD = timedelta(days=366)
_TEXT_LIMIT = 4000
# Enough runs to see a short gap inside any weekly pattern.
_GAP_SAMPLES = 64
_COLUMNS = "id, chat_id, text, cron, task, next_run"


class ScheduleError(ValueError):
    """The request cannot be scheduled; the text goes back to the model."""


@dataclass(frozen=True, slots=True)
class Post:
    id: int
    chat_id: int
    text: str
    cron: str
    # Something to do with her tools at that time, not only words to say.
    task: bool
    next_run: datetime

    def describe(self, zone: tzinfo) -> dict[str, object]:
        return {
            "id": self.id,
            "text": self.text,
            "cron": self.cron,
            "task": self.task,
            "next_run": f"{self.next_run.astimezone(zone):%Y-%m-%d %H:%M %A}",
        }


def next_run(cron: str, after: datetime, zone: tzinfo) -> datetime:
    try:
        run = next_run_utc(parse_cron(cron), after, zone)
    except ValueError as exc:
        raise ScheduleError("cron is not valid") from exc
    if run is None:
        raise ScheduleError("cron never fires")
    return run


def _first_cron_run(cron: str, now: datetime, zone: tzinfo) -> datetime:
    runs = [next_run(cron, now, zone)]
    while len(runs) < _GAP_SAMPLES and runs[-1] - now < timedelta(days=8):
        runs.append(next_run(cron, runs[-1], zone))
    if any(later - earlier < _MIN_INTERVAL for earlier, later in pairwise(runs)):
        raise ScheduleError("more often than once in 30 minutes is not allowed")
    return runs[0]


def _local_moment(at: str, zone: tzinfo) -> datetime:
    try:
        moment = datetime.fromisoformat(at.strip())
    except ValueError as exc:
        raise ScheduleError("time is not valid, use YYYY-MM-DDTHH:MM") from exc
    return moment if moment.tzinfo else moment.replace(tzinfo=zone)


def _one_time(at: str, now: datetime, zone: tzinfo) -> datetime:
    moment = _local_moment(at, zone)
    if moment <= now:
        raise ScheduleError("this time is already past")
    if moment - now > _MAX_AHEAD:
        raise ScheduleError("more than a year ahead is not allowed")
    return moment.astimezone(UTC)


class Posts:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self.zone = zone

    def add(
        self,
        chat_id: int,
        text: str,
        *,
        cron: str,
        at: str,
        created_by: int,
        task: bool = False,
    ) -> Post:
        body = text.strip()[:_TEXT_LIMIT]
        if not body:
            raise ScheduleError("text is empty")
        run = self._first_run(cron, at)
        existing = self.of_chat(chat_id)
        wanted = (body, cron, run)
        same = [p for p in existing if (p.text, p.cron, p.next_run) == wanted]
        if same:
            return same[0]
        if len(existing) >= _MAX_PER_CHAT:
            raise ScheduleError(f"this chat already has {_MAX_PER_CHAT} posts")
        self._db.write(
            "INSERT INTO posts (chat_id, text, cron, next_run, created_by, task) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            chat_id,
            body,
            cron,
            run.timestamp(),
            created_by,
            int(task),
        )
        return max(self.of_chat(chat_id), key=lambda post: post.id)

    def _first_run(self, cron: str, at: str) -> datetime:
        now = datetime.now(UTC)
        if cron:
            return _first_cron_run(cron, now, self.zone)
        return _one_time(at, now, self.zone)

    def of_chat(self, chat_id: int) -> list[Post]:
        return self._select("chat_id = ? ORDER BY next_run", chat_id)

    def due(self, chat_id: int, now: float) -> list[Post]:
        return self._select(
            "chat_id = ? AND next_run <= ? ORDER BY next_run", chat_id, now
        )

    def chats_due(self, now: float) -> set[int]:
        rows = self._db.rows(
            "SELECT DISTINCT chat_id FROM posts WHERE next_run <= ?", now
        )
        return {int(row[0]) for row in rows}

    def cancel(self, chat_id: int, post_id: int) -> bool:
        return (
            self._db.write(
                "DELETE FROM posts WHERE chat_id = ? AND id = ?", chat_id, post_id
            )
            > 0
        )

    def advance(self, post: Post, now: datetime) -> None:
        """Move a repeating post to its next run; drop a one-time one."""
        if not post.cron:
            self._db.write("DELETE FROM posts WHERE id = ?", post.id)
            return
        self._db.write(
            "UPDATE posts SET next_run = ? WHERE id = ?",
            next_run(post.cron, now, self.zone).timestamp(),
            post.id,
        )

    def _select(self, where: str, *params: object) -> list[Post]:
        sql = f"SELECT {_COLUMNS} FROM posts WHERE {where}"  # noqa: S608 - constants only
        rows = self._db.rows(sql, *params)
        return [
            Post(*row[:4], bool(row[4]), datetime.fromtimestamp(row[5], UTC))
            for row in rows
        ]
