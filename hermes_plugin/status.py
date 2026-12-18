"""Her pinned status in the owner's chat: one message in her own words.

She writes it when she likes, from any turn or a cron worker; the gateway
edits the pinned message on its next tick, so a change makes no sound.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from .config.settings import settings
from .db import Database
from .outbox import Outbox

logger = logging.getLogger(__name__)

_NAME = "vanessa_status"
_REMOVE = 2  # pending value: take this chat's copy down
_SCHEMA: dict[str, Any] = {
    "name": _NAME,
    "description": (
        "Your pinned status in the owner's chat: one message you edit, so it "
        "makes no sound. It is your state at a glance, like a status line: "
        "for example how long you have been up, how your last update went, "
        "what you are busy with or how you feel. Talks and news belong in "
        "the chats, not here. Your words, written whenever you like; the "
        "owner does not read commit hashes. "
        "Something that needs them now goes as a normal message instead."
    ),
    "parameters": {
        "type": "object",
        "properties": {"text": {"type": "string", "description": "The whole status."}},
        "required": ["text"],
    },
}


class Status:
    def __init__(self, db: Database, outbox: Outbox) -> None:
        self._db = db
        self._outbox = outbox

    def register(self, ctx: Any) -> None:
        ctx.register_tool(name=_NAME, toolset=_NAME, schema=_SCHEMA, handler=self._tool)

    def _tool(self, args: dict[str, Any] | None, **_: Any) -> str:
        text = str((args or {}).get("text") or "").strip()
        if not text:
            return json.dumps({"error": "the status is empty"})
        chat_id = self._owner_chat()
        if chat_id is None:
            return json.dumps({"error": "no owner chat is known"})
        self._db.write(
            "INSERT INTO status (chat_id, text, pending) VALUES (?, ?, 1) "
            "ON CONFLICT(chat_id) DO UPDATE SET text = excluded.text, pending = 1",
            chat_id,
            text,
        )
        # One status: a copy left in another chat is taken down.
        self._db.write(
            "UPDATE status SET pending = ? WHERE chat_id != ?", _REMOVE, chat_id
        )
        return json.dumps({"saved": True, "shows": "within a minute"})

    def _owner_chat(self) -> int | None:
        """The owner's private chat they wrote in last: the one they read."""
        owners = sorted(settings.owner_ids)
        if not owners:
            return None
        marks = ",".join("?" * len(owners))
        rows = self._db.rows(
            f"SELECT chat_id FROM messages WHERE role = 'user' AND chat_id IN ({marks}) "  # noqa: S608 - only placeholders
            "ORDER BY created_at DESC LIMIT 1",
            *owners,
        )
        return int(rows[0][0]) if rows else owners[0]

    async def tick(self) -> None:
        rows = self._db.rows(
            "SELECT chat_id, text, message_id, pending FROM status WHERE pending != 0"
        )
        for chat_id, text, message_id, pending in rows:
            if pending == _REMOVE:
                await self._remove(chat_id, message_id)
            else:
                await self._show(chat_id, text, message_id)

    async def _remove(self, chat_id: int, message_id: int | None) -> None:
        self._db.write("DELETE FROM status WHERE chat_id = ?", chat_id)
        if message_id:
            await self._outbox.delete(chat_id, message_id)

    async def _show(self, chat_id: int, text: str, message_id: int | None) -> None:
        # Off the queue first: a refused edit is not tried forever.
        self._db.write("UPDATE status SET pending = 0 WHERE chat_id = ?", chat_id)
        if message_id and await self._outbox.edit(chat_id, message_id, text):
            return
        await self._post(int(chat_id), str(text))

    async def _post(self, chat_id: int, text: str) -> None:
        """The first status, or the old one was deleted: a new pinned one."""
        message_id = await self._outbox.post(chat_id, text)
        if message_id is None:
            return
        self._db.write(
            "UPDATE status SET message_id = ? WHERE chat_id = ?", message_id, chat_id
        )
        await self._outbox.pin(chat_id, message_id)
