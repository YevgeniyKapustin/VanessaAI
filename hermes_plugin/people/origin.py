"""Where she heard a note: she remembers it everywhere, and knows its source."""

from __future__ import annotations

from html import escape

from .archive import Note


def origin(note: Note, here: int, groups: dict[int, str]) -> str:
    """Empty when the note comes from this chat; else a short mark of its source."""
    if note.chat_id is None or note.chat_id == here:
        return ""
    if note.chat_id > 0:
        return " (told you in a private chat)"
    title = escape(groups.get(note.chat_id) or "без названия")
    return f" (from the group «{title}»)"
