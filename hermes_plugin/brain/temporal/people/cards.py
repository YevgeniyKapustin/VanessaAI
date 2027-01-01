"""A person and a note as she reads them in her memory."""

from __future__ import annotations

from html import escape

from ...amygdala import attitude
from ..lines import clean
from .archive import Note, Person
from .origin import origin


def card(
    person: Person, facts: list[Note] | None, here: int, groups: dict[int, str]
) -> str:
    """``facts``: what she remembers of them; None for the portrait alone."""
    names = ", ".join((person.name, *person.aliases))
    feel = attitude.words(person.warmth)
    who = f"{escape(names)} (id:{person.user_id})" + (f", {feel}" if feel else "")
    text = f"- {who}: {clean(person.portrait)}"
    if facts is None:
        return text
    remembered = "; ".join(
        f"{clean(note.body)}{origin(note, here, groups)}" for note in facts
    )
    return f"{text} Remembered: {remembered or '—'}"


def note_line(note: Note, about: str, here: int, groups: dict[int, str]) -> str:
    """``about``: whose fact it is; empty for a note of a chat."""
    whose = f"{escape(about)}: " if about else ""
    return (
        f"- {whose}[{note.kind}] {escape(note.title)}: {clean(note.body)}"
        f"{origin(note, here, groups)}"
    )
