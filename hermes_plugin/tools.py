"""Vanessa's own tools. Who may call which one is decided in ``policy``."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

from .attach import lost
from .config.settings import settings
from .diary import Diary
from .files import for_guest
from .journal import Journal
from .outbox import Outbox
from .people import PERSONAL, Archive, origin
from .policy import full_access
from .proxy import is_proxy_question
from .schedule import Posts
from .schedule.posts import ScheduleError
from .text_format import polish
from .tool_schemas import VPN_SCHEMA, own_schemas
from .turns import Turn, Turns
from .vpn import Lease
from .vpn.tool import on_vpn

logger = logging.getLogger(__name__)

_SEND_TIMEOUT = 20.0
_VPN = "vanessa_vpn"


class ToolError(ValueError):
    """Told to the model as the tool result."""


class Tools:
    def __init__(
        self,
        turns: Turns,
        journal: Journal,
        archive: Archive,
        posts: Posts,
        outbox: Outbox,
        diary: Diary,
        lease: Lease | None = None,
    ) -> None:
        self._diary = diary
        self._turns = turns
        self._journal = journal
        self._archive = archive
        self._posts = posts
        self._outbox = outbox
        self._lease = lease
        self.schemas = {**own_schemas(), **({_VPN: VPN_SCHEMA} if lease else {})}
        self._handlers: dict[str, Callable[[Turn, dict[str, Any]], Any]] = {
            "vanessa_archive": self._on_archive,
            "vanessa_schedule": self._on_schedule,
            "vanessa_meanwhile": self._on_meanwhile,
            "vanessa_post": self._on_post,
            "vanessa_ask_owner": self._on_ask_owner,
            "vanessa_diary": lambda _turn, args: {
                "written": diary.write(str(args.get("text") or ""))
            },
            _VPN: lambda _turn, args: on_vpn(lease, args),
        }

    def register(self, ctx: Any) -> None:
        # Every tool is registered; without a VPN profile Hermes hides it with check_fn.
        for name, schema in {**own_schemas(), _VPN: VPN_SCHEMA}.items():
            ctx.register_tool(
                name=name,
                toolset="vanessa",
                schema={"name": name, **schema},
                handler=self._wrap(name),
                check_fn=self._vpn_ready if name == _VPN else None,
                default_platforms=("telegram",),
            )

    def _vpn_ready(self) -> bool:
        return self._lease is not None

    def _wrap(self, name: str) -> Callable[..., str]:
        def run(args: dict[str, Any], **_: Any) -> str:
            turn = self._turns.current()
            if turn is None:
                return json.dumps({"error": "works only in a Telegram chat"})
            try:
                result = self._handlers[name](turn, args or {})
            except ValueError as exc:  # ToolError, ScheduleError, bad numbers
                result = {"error": str(exc)}
            return json.dumps(result, ensure_ascii=False)

        return run

    def _on_archive(self, turn: Turn, args: dict[str, Any]) -> Any:
        action, text = args.get("action"), str(args.get("text") or "")
        if action == "search":
            return self._found(turn, text)
        if action == "add":
            return {"saved": self._remember(turn, text, args)}
        if action == "delete":
            return {"deleted": self._forget(turn, args)}
        raise ToolError("unknown action")

    def _forget(self, _turn: Turn, args: dict[str, Any]) -> bool:
        return self._archive.forget(int(args.get("id") or 0))

    def _found(self, turn: Turn, text: str) -> list[dict[str, Any]]:
        names = {person.user_id: person.name for person in self._archive.people()}
        here, groups = turn.message.chat_id, self._journal.groups()
        return [
            {
                "id": note.id,
                "about": names.get(note.user_id, "chat"),
                "kind": note.kind,
                "title": note.title,
                "text": note.body + origin(note, here, groups),
            }
            for note in self._archive.search(text)
        ]

    def _remember(self, turn: Turn, text: str, args: dict[str, Any]) -> bool:
        kind = str(args.get("kind") or "fact")
        about = (
            int(args.get("user_id") or turn.message.sender_id)
            if kind in PERSONAL
            else None
        )
        if about is not None and self._archive.person(about) is None:
            raise ToolError("unknown person")
        title = str(args.get("title") or "")
        return self._archive.add(
            kind, text, chat_id=turn.message.chat_id, user_id=about, title=title
        )

    def _on_schedule(self, turn: Turn, args: dict[str, Any]) -> Any:
        chat_id, action = turn.message.chat_id, args.get("action")
        if action == "list":
            return [
                post.describe(self._posts.zone) for post in self._posts.of_chat(chat_id)
            ]
        if action == "cancel":
            return {"cancelled": self._posts.cancel(chat_id, int(args.get("id") or 0))}
        if action != "add":
            raise ScheduleError("unknown action")
        return self._add_post(turn, args)

    def _add_post(self, turn: Turn, args: dict[str, Any]) -> Any:
        task = bool(args.get("task"))
        if task and not full_access(turn.message.sender_id):
            raise ScheduleError("only the owner may schedule a task, a post is fine")
        post = self._posts.add(
            turn.message.chat_id,
            str(args.get("text") or ""),
            wish=str(args.get("wish") or ""),
            first=str(args.get("first") or ""),
            created_by=turn.message.sender_id,
            task=task,
        )
        return post.describe(self._posts.zone)

    def _on_meanwhile(self, turn: Turn, args: dict[str, Any]) -> Any:
        message, text = turn.message, str(args.get("text") or "")
        if not full_access(message.sender_id):
            text = for_guest(text)
        name = None if message.private else message.sender_name
        return {"sent": self._send(turn, message.chat_id, polish(text, name)) is not None}

    def _on_post(self, turn: Turn, args: dict[str, Any]) -> Any:
        chat_id = int(args.get("chat_id") or 0)
        if chat_id not in self._journal.groups():
            raise ToolError("unknown chat, use an id from the list of your groups")
        message_id = self._send(turn, chat_id, str(args.get("text") or ""))
        return {"sent": message_id is not None, "message_id": message_id}

    def _on_ask_owner(self, turn: Turn, args: dict[str, Any]) -> Any:
        text, message = str(args.get("question") or "").strip(), turn.message
        if text and is_proxy_question(message):
            title = self._journal.groups().get(message.chat_id) or "the agents' chat"
            text = f"A question from «{title}» by {message.sender_name}:\n{text}"
        owners = sorted(settings.owner_ids)
        return {"sent": bool(owners) and self._send(turn, owners[0], text) is not None}

    def _send(self, turn: Turn, chat_id: int, text: str) -> int | None:
        """The Telegram id of the sent message; None when it did not go."""
        if not text.strip():
            raise ToolError("text is empty")
        if missing := lost(text):
            raise ToolError(f"nothing sent, cannot attach {', '.join(missing)}")
        future = asyncio.run_coroutine_threadsafe(
            self._outbox.share(chat_id, text.strip()), turn.loop
        )
        try:
            return future.result(_SEND_TIMEOUT)
        except TimeoutError:
            future.cancel()
            return None
