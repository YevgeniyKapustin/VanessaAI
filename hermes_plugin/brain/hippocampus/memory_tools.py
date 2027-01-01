"""Her own tools that write to no chat: her memory and her diary."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from ...shared import Shared
from ...spinal_cord.signal import Signal
from ..motor_cortex.tool_call import ToolError, in_talk
from ..motor_cortex.tool_schemas import everywhere
from ..temporal.people import PERSONAL, origin


class MemoryTools:
    def __init__(self, shared: Shared, here: Callable[[], Signal | None]) -> None:
        """``here``: the message the calling turn answers."""
        self._journal = shared.journal
        self._archive = shared.archive
        self._diary = shared.diary
        self._here = here

    def register(self, ctx: Any, channels: Iterable[str]) -> None:
        """``channels``: where she has them."""
        handlers = {
            "vanessa_archive": self._on_archive,
            "vanessa_diary": self._on_diary,
        }
        for name, schema in everywhere().items():
            ctx.register_tool(
                name=name,
                # Hermes shows a set of tools whole: these are apart from the rest.
                toolset="vanessa_memory",
                schema={"name": name, **schema},
                handler=in_talk(handlers[name], self._here),
                default_platforms=tuple(channels),
            )

    def _on_diary(self, _message: Signal, args: dict[str, Any]) -> Any:
        return {"written": self._diary.write(str(args.get("text") or ""))}

    def _on_archive(self, message: Signal, args: dict[str, Any]) -> Any:
        action, text = args.get("action"), str(args.get("text") or "")
        if action == "search":
            return self._found(message, text)
        if action == "add":
            return {"saved": self._remember(message, text, args)}
        if action == "delete":
            return {"deleted": self._archive.forget(int(args.get("id") or 0))}
        raise ToolError("unknown action")

    def _found(self, message: Signal, text: str) -> list[dict[str, Any]]:
        names = {person.user_id: person.name for person in self._archive.people()}
        groups = self._journal.groups()
        return [
            {
                "id": note.id,
                "about": names.get(note.user_id, "chat"),
                "kind": note.kind,
                "title": note.title,
                "text": note.body + origin(note, message.chat_id, groups),
            }
            for note in self._archive.search(text)
        ]

    def _remember(self, message: Signal, text: str, args: dict[str, Any]) -> bool:
        kind = str(args.get("kind") or "fact")
        about = (
            int(args.get("user_id") or message.sender_id) if kind in PERSONAL else None
        )
        if about is not None and self._archive.person(about) is None:
            raise ToolError("unknown person")
        title = str(args.get("title") or "")
        return self._archive.add(
            kind, text, chat_id=message.chat_id, user_id=about, title=title
        )
