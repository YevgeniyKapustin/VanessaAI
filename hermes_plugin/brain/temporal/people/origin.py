"""Where she heard a note: she remembers it everywhere, and knows its source."""

from __future__ import annotations

from html import escape

from ....spinal_cord.signal import is_group
from .archive import Note


def origin(note: Note, here: int, groups: dict[int, str]) -> str:
    """Empty when the note comes from this chat; else a short mark of its source."""
    if note.chat_id is None or note.chat_id == here:
        return ""
    if not is_group(note.chat_id):
        return " (told you in a private chat)"
    title = escape(groups.get(note.chat_id) or "untitled")
    return f" (from the group «{title}»)"
