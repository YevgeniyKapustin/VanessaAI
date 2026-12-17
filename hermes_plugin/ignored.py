"""Whom she ignores in which chat, kept over a restart."""

from __future__ import annotations

from .db import Database


class IgnoreList:
    def __init__(self, db: Database) -> None:
        self._db = db

    def ignore(self, chat_id: int, user_id: int) -> None:
        if user_id > 0:
            self._db.write(
                "INSERT OR IGNORE INTO ignored VALUES (?, ?)", chat_id, user_id
            )

    def unignore(self, chat_id: int, user_id: int) -> None:
        self._db.write(
            "DELETE FROM ignored WHERE chat_id = ? AND user_id = ?", chat_id, user_id
        )

    def is_ignored(self, chat_id: int, user_id: int) -> bool:
        return bool(
            self._db.rows(
                "SELECT 1 FROM ignored WHERE chat_id = ? AND user_id = ?",
                chat_id,
                user_id,
            )
        )
