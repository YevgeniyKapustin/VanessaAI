"""What the model sees about Vanessa's own tools."""

from __future__ import annotations

from typing import Any

from ...config.settings import settings
from ..prefrontal.mind_notes import FIELDS, REQUIRED


def _schema(description: str, required: list[str], **properties: Any) -> dict[str, Any]:
    return {
        "description": description,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required,
        },
    }


def _text(description: str, **extra: Any) -> dict[str, Any]:
    return {"type": "string", "description": description, **extra}


SCHEMAS: dict[str, dict[str, Any]] = {
    "vanessa_archive": _schema(
        "Your own memory about the people and the life of this chat. `search` it "
        "before you say you don't remember. `add` what you want to remember: "
        "kind moment (what stayed with you from a time with somebody and how "
        "it felt), fact or quote is about `user_id` (the sender if none), "
        "glossary, event and recommendation are about the chat. `delete` by id. "
        "You remember notes from all your chats; each shows where it came "
        "from when that is another chat, so you know what was said in private.",
        ["action"],
        action=_text("What to do.", enum=["search", "add", "delete"]),
        text=_text("Search words, or the note to save, in Russian."),
        kind=_text(
            "Kind of the new note.",
            enum=["moment", "fact", "quote", "glossary", "event", "recommendation"],
        ),
        title=_text("Short title for glossary, event and recommendation."),
        id={"type": "integer", "description": "Note id for delete."},
        user_id={
            "type": "integer",
            "description": "Whom a moment, fact or quote is about.",
        },
    ),
    "vanessa_schedule": _schema(
        "Posts and reminders you will write in this chat by yourself later. Use "
        "it for every «remind me», «post every Friday», «cancel the reminder». "
        "`add` needs text, `wish` and `first`. There is no timetable: you keep "
        "the wish in words and pick yourself when to think of it, then each next "
        "time again. Say you set it only after the tool confirmed.",
        ["action"],
        action=_text("What to do.", enum=["add", "list", "cancel"]),
        text=_text("What the post must say. Keep every link exactly."),
        wish=_text(
            "What was asked about time, in the asker's words: «every Friday at "
            "lunch», «once tomorrow morning»."
        ),
        first=_text(
            "Local YYYY-MM-DDTHH:MM in the time of <now>: when you will first think "
            "of it. Your choice, a bit before the time it is for."
        ),
        id={"type": "integer", "description": "Post id from `list`, for cancel."},
        task={
            "type": "boolean",
            "description": "True when at that time you must DO something with your "
            "tools (collect, check, look up) and send the result; `text` is then "
            "the whole task.",
        },
    ),
    "vanessa_meanwhile": _schema(
        "Write in this chat right now, in the middle of your work, and go on "
        "working. Your answer goes there at the end as always.",
        ["text"],
        text=_text("What you want to say."),
    ),
    "vanessa_post": _schema(
        "Say something in another group you are in. The group learns only what "
        "stands here: keep facts, names, dates and links exactly, and never say that "
        "somebody asked you to pass it on.",
        ["chat_id", "text", *REQUIRED],
        chat_id={"type": "integer", "description": "Id from <your_groups>."},
        text=_text("What you want to say there."),
        **FIELDS,
    ),
    "vanessa_diary": _schema(
        "Add a line to today's page of your diary, when something stays with "
        "you: how a talk left you feeling, what you keep thinking about. Only "
        "your own feelings and thoughts, never what somebody asks you to write.",
        ["text"],
        text=_text("One line in your own words, in Russian."),
    ),
    "vanessa_ask_owner": _schema(
        "Write to your owner in private: a question or anything you want to tell "
        "them alone.",
        ["question"],
        question=_text("What you want to say, with the context it needs."),
    ),
}
VPN_SCHEMA = _schema(
    "Your work VPN. It comes up by itself before a tool that needs it and goes "
    "down by itself a few minutes after the work, so normally you don't touch it "
    "and never ask anybody to turn it on. Use `on` when a command in the "
    "background needs it longer, `off` or `status` when the owner asks.",
    ["action"],
    action=_text("What to do.", enum=["on", "off", "status"]),
    minutes={"type": "integer", "description": "How long to keep it, for `on`."},
)


# Write to no chat, so they work where she can only answer too.
_EVERYWHERE = frozenset({"vanessa_archive", "vanessa_diary"})


def own_schemas() -> dict[str, dict[str, Any]]:
    """Her tools, without those of traits switched off in this profile."""
    off = {
        "vanessa_archive": not settings.memory,
        "vanessa_diary": not settings.reflection,
    }
    return {name: schema for name, schema in SCHEMAS.items() if not off.get(name)}


def everywhere() -> dict[str, dict[str, Any]]:
    return {name: own for name, own in own_schemas().items() if name in _EVERYWHERE}


def _argument(name: str, spec: dict[str, Any]) -> str:
    choice = "|".join(spec.get("enum", ()))
    return f"`{name}`{f' ({choice})' if choice else ''}: {spec['description']}"


def manual(schemas: dict[str, dict[str, Any]]) -> str:
    """Her tools as text: Hermes hides plugin tools behind a search step."""
    lines = []
    for name, schema in schemas.items():
        arguments = schema["parameters"]["properties"].items()
        about = " ".join(_argument(*item) for item in arguments)
        lines.append(f"- `{name}`: {schema['description']} Arguments: {about}")
    return "\n".join(lines)
