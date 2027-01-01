"""What she means to write or do later, and when she will think of it again.

No timetable: the person's wish stays in words, and every moment to think
of it again is her own choice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, tzinfo

from ....db import Database

_COLUMNS = "id, chat_id, text, wish, task, next_run, done_at"


class ScheduleError(ValueError):
    """The request cannot be kept; the text goes back to the model."""


@dataclass(frozen=True, slots=True)
class Post:
    id: int
    chat_id: int
    text: str
    # What the person asked about time, in their words.
    wish: str
    # Something to do with her tools, not only words to say.
    task: bool
    # When she will think of it again.
    next_run: float
    # Set once she took care of it this time: next she picks the next moment.
    done_at: float | None

    def describe(self, zone: tzinfo) -> dict[str, object]:
        return {
            "id": self.id,
            "text": self.text,
            "wish": self.wish,
            "task": self.task,
            "think_of_it": f"{local(self.next_run, zone):%Y-%m-%d %H:%M %A}",
        }


def local(moment: float, zone: tzinfo) -> datetime:
    return datetime.fromtimestamp(moment, zone)


def _moment(at: str, zone: tzinfo) -> float:
    try:
        moment = datetime.fromisoformat(at.strip())
    except ValueError as exc:
        raise ScheduleError("`first` is not valid, use YYYY-MM-DDTHH:MM") from exc
    return (moment if moment.tzinfo else moment.replace(tzinfo=zone)).timestamp()


class Posts:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self.zone = zone

    def add(
        self,
        chat_id: int,
        text: str,
        *,
        wish: str,
        first: str,
        created_by: int,
        task: bool = False,
    ) -> Post:
        body = text.strip()
        if not body:
            raise ScheduleError("text is empty")
        moment = _moment(first, self.zone)
        same = [p for p in self.of_chat(chat_id) if (p.text, p.wish) == (body, wish)]
        if same:
            return same[0]
        self._db.write(
            "INSERT INTO posts (chat_id, text, wish, next_run, created_by, task) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            chat_id,
            body,
            wish.strip(),
            moment,
            created_by,
            int(task),
        )
        return max(self.of_chat(chat_id), key=lambda post: post.id)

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
        sql = "DELETE FROM posts WHERE chat_id = ? AND id = ?"
        return self._db.write(sql, chat_id, post_id) > 0

    def rest(self, post: Post, at: float) -> None:
        """Not yet: she looks again at ``at``."""
        self._db.write("UPDATE posts SET next_run = ? WHERE id = ?", at, post.id)

    def settle(self, post: Post, now: float) -> None:
        """Taken care of this time; she picks the next moment right away."""
        sql = "UPDATE posts SET done_at = ?, next_run = ? WHERE id = ?"
        self._db.write(sql, now, now, post.id)

    def plan(self, post: Post, at: float) -> None:
        sql = "UPDATE posts SET done_at = NULL, next_run = ? WHERE id = ?"
        self._db.write(sql, at, post.id)

    def drop(self, post: Post) -> None:
        self._db.write("DELETE FROM posts WHERE id = ?", post.id)

    def _select(self, where: str, *params: object) -> list[Post]:
        sql = f"SELECT {_COLUMNS} FROM posts WHERE {where}"  # noqa: S608 - constants only
        return [
            Post(r[0], r[1], r[2], r[3], bool(r[4]), r[5], r[6])
            for r in self._db.rows(sql, *params)
        ]
