"""Pictures of the chats: kept, described, shown to her and sent again.

Hermes shows her only the picture of the message she answers, and cleans its
cache. The album keeps the ones people sent between her answers too.
"""

from __future__ import annotations

import logging
import re
import shutil
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from ...config.settings import settings
from ...db import Database
from ...spinal_cord.signal import Signal
from .glimpse import file_name

logger = logging.getLogger(__name__)

_SCHEMA = """CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    sender_name TEXT NOT NULL,
    file TEXT NOT NULL,
    caption TEXT NOT NULL DEFAULT '',
    tries INTEGER NOT NULL DEFAULT 0,
    seen INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
)"""
_KEEP_PER_CHAT = 150
# The list comes with every turn, and she rarely sends a picture again.
_LISTED = 4
_LISTED_CAPTION = 120
_MAX_TRIES = 3
_MAX_SHOWN = 2
# A question about «this picture» comes soon after it.
_FRESH_SECONDS = 15 * 60
_CAPTION_LIMIT = 300
_WORD = re.compile(r"\w{4,}")
Describe = Callable[[Path], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class Photo:
    id: int
    sender_name: str
    caption: str
    created_at: float
    shown_now: bool = False


def _stems(text: str) -> set[str]:
    """Words without their endings: "cats" finds "cat"."""
    words = _WORD.findall(text.casefold())
    return {word[: max(3, len(word) - 2)] for word in words}


class Album:
    def __init__(self, db: Database, folder: Path, describe: Describe) -> None:
        self.db = self._db = db
        self._folder = folder
        self._describe = describe
        self._shown: dict[int, frozenset[int]] = {}
        db.write(_SCHEMA)

    def add(self, message: Signal) -> None:
        """Keep the pictures that came with this message."""
        for source in message.pictures:
            self._keep(message, Path(source))

    def take(self, picture: bytes) -> Path:
        """A photo of her own. It lies in her private chat with her owner."""
        self._folder.mkdir(parents=True, exist_ok=True)
        chat_id = min(settings.owner_ids, default=0)
        name = f"{chat_id}_own_{time.time_ns() // 1_000_000}.jpg"
        (self._folder / name).write_bytes(picture)
        self._put(chat_id, settings.name, name, seen=True)
        return self._folder / name

    def show(self, message: Signal) -> tuple[str, ...]:
        """She answers now: the fresh pictures of the chat she has not seen."""
        own, older = self._unseen(message)
        self._shown[message.chat_id] = frozenset(row[0] for row in (*own, *older))
        self._db.write("UPDATE photos SET seen = 1 WHERE chat_id = ?", message.chat_id)
        return tuple(str(self._folder / row[1]) for row in older)

    def tell(self, message: Signal) -> str:
        """The same in words, for the middle of her work: no picture gets in there.

        One not described yet stays for the next time.
        """
        own, older = self._unseen(message)
        told = [row for row in older if row[3]]
        for number, *_ in (*own, *told):
            self._db.write("UPDATE photos SET seen = 1 WHERE id = ?", number)
        return "; ".join(f"{sender}: {caption}" for _, _, sender, caption in told)

    def _unseen(self, message: Signal) -> tuple[list[tuple], list[tuple]]:
        """Of this very message, and the ones before it, the oldest first."""
        rows = self._db.rows(
            "SELECT id, file, sender_name, caption FROM photos "
            "WHERE chat_id = ? AND seen = 0 AND created_at > ? ORDER BY id DESC",
            message.chat_id,
            time.time() - _FRESH_SECONDS,
        )
        own = len(message.pictures)
        return rows[:own], rows[own : max(own, _MAX_SHOWN)][::-1]

    def listing(self, chat_id: int, query: str) -> list[Photo]:
        """The last pictures of the chat and older ones that match the words."""
        rows = self._db.rows(
            "SELECT id, sender_name, caption, created_at FROM photos "
            "WHERE chat_id = ? ORDER BY id DESC",
            chat_id,
        )
        stems = _stems(query)
        older = [
            row
            for row in rows[_LISTED:]
            if any(stem in row[2].casefold() for stem in stems)
        ]
        shown = self._shown.get(chat_id, frozenset())
        return [
            Photo(
                number, sender, caption[:_LISTED_CAPTION], at, shown_now=number in shown
            )
            for number, sender, caption, at in (*rows[:_LISTED], *older[:_LISTED])
        ]

    def file(self, chat_id: int, number: int) -> Path | None:
        """Only of this very chat: a number from another one finds nothing."""
        found = self._db.rows(
            "SELECT file FROM photos WHERE chat_id = ? AND id = ?", chat_id, number
        )
        path = self._folder / found[0][0] if found else None
        return path if path and path.is_file() else None

    async def tick(self) -> None:
        """Describe new pictures, so that she can find them by meaning."""
        rows = self._db.rows(
            "SELECT id, file FROM photos WHERE caption = '' AND tries < ? "
            "ORDER BY id DESC LIMIT 3",
            _MAX_TRIES,
        )
        for number, file in rows:
            self._db.write("UPDATE photos SET tries = tries + 1 WHERE id = ?", number)
            await self.caption(number, file)

    async def caption(self, number: int, file: str) -> str:
        """Looked at and written down, once for every use of it."""
        said = " ".join((await self._describe(self._folder / file)).split())
        said = said[:_CAPTION_LIMIT]
        self._db.write("UPDATE photos SET caption = ? WHERE id = ?", said, number)
        return said

    def _keep(self, message: Signal, source: Path) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        name = file_name(message, source)
        try:
            shutil.copyfile(source, self._folder / name)
        except OSError:
            logger.warning("picture was not kept", exc_info=True)
            return
        self._put(message.chat_id, message.sender_name, name, seen=False)

    def _put(self, chat_id: int, sender: str, name: str, *, seen: bool) -> None:
        self._db.write(
            "INSERT INTO photos (chat_id, sender_name, file, seen, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            chat_id,
            sender,
            name,
            int(seen),
            time.time(),
        )
        self._forget_old(chat_id)

    def _forget_old(self, chat_id: int) -> None:
        old = self._db.rows(
            "SELECT id, file FROM photos WHERE chat_id = ? "
            "ORDER BY id DESC LIMIT -1 OFFSET ?",
            chat_id,
            _KEEP_PER_CHAT,
        )
        for number, file in old:
            (self._folder / file).unlink(missing_ok=True)
            self._db.write("DELETE FROM photos WHERE id = ?", number)
