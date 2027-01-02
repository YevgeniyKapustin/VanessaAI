"""What the model sees about her tools for the night."""

from __future__ import annotations

from typing import Any

from ..temporal.people.archive import KINDS

SCHEMAS: dict[str, dict[str, Any]] = {
    "vanessa_day": {
        "description": "The talk of one of your chats since you last slept.",
        "parameters": {
            "type": "object",
            "properties": {
                "chat_id": {"type": "integer", "description": "Id from <your_chats>."},
            },
            "required": ["chat_id"],
        },
    },
    "vanessa_people": {
        "description": (
            "What you know about people and your chats. `people` lists everybody "
            "you know. `person` shows one person: your portrait of them and the "
            "notes about them, with ids. `portrait` replaces your portrait of a "
            "person with `text`. `note` keeps a note: a moment (what stayed with you "
            "from a time with them and how it felt), a fact or a quote is about "
            "`user_id`; glossary, event and recommendation are about the chat. "
            "A note keeps the chat it came from, `chat_id`. `forget` drops "
            "a note by `id`. `same`: `user_id` and `other_id` are two accounts of "
            "one person."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["people", "person", "portrait", "note", "forget", "same"],
                },
                "user_id": {"type": "integer", "description": "The person."},
                "other_id": {"type": "integer", "description": "For same."},
                "chat_id": {"type": "integer", "description": "Id from <your_chats>."},
                "text": {"type": "string", "description": "Portrait or note."},
                "kind": {"type": "string", "enum": list(KINDS)},
                "title": {"type": "string", "description": "Short title of a note."},
                "id": {"type": "integer", "description": "Note id for forget."},
            },
            "required": ["action"],
        },
    },
}
