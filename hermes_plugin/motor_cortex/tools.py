"""Her own tools that write to chats. Who may call which is for ``policy`` to say."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Iterable
from typing import Any

from ..access.policy import full_access
from ..access.proxy import is_proxy_question
from ..broca.files import for_guest
from ..broca.text_format import polish
from ..config.settings import settings
from ..hippocampus.journal import Journal
from ..prefrontal.mind import Mind
from ..prefrontal.mind_notes import noted
from ..prefrontal.schedule import Posts
from ..prefrontal.schedule.posts import ScheduleError
from ..prefrontal.thought import read
from ..spinal_cord.attach import lost
from ..spinal_cord.outbox import Outbox
from ..thalamus.turns import Turn, Turns
from .tool_call import ToolError, in_talk
from .tool_schemas import VPN_SCHEMA, everywhere, own_schemas
from .vpn import Lease
from .vpn.tool import on_vpn

logger = logging.getLogger(__name__)

_SEND_TIMEOUT = 20.0
_VPN = "vanessa_vpn"


class Tools:
    def __init__(
        self,
        turns: Turns,
        journal: Journal,
        posts: Posts,
        outbox: Outbox,
        mind: Mind,
        lease: Lease | None = None,
    ) -> None:
        self._turns = turns
        self._journal = journal
        self._posts = posts
        self._outbox = outbox
        self._mind = mind
        self._lease = lease
        # All she has where her whole brain hears, for the prompt there.
        self.schemas = {**own_schemas(), **({_VPN: VPN_SCHEMA} if lease else {})}
        self._handlers: dict[str, Callable[[Turn, dict[str, Any]], Any]] = {
            "vanessa_schedule": self._on_schedule,
            "vanessa_meanwhile": self._on_meanwhile,
            "vanessa_post": self._on_post,
            "vanessa_ask_owner": self._on_ask_owner,
            _VPN: lambda _turn, args: on_vpn(lease, args),
        }

    def register(self, ctx: Any, channels: Iterable[str]) -> None:
        """``channels``: where she has them."""
        # Every tool is registered; without a VPN profile Hermes hides it with check_fn.
        schemas = {**own_schemas(), _VPN: VPN_SCHEMA}
        for name in (name for name in schemas if name not in everywhere()):
            ctx.register_tool(
                name=name,
                toolset="vanessa",
                schema={"name": name, **schemas[name]},
                handler=in_talk(self._handlers[name], self._turns.current),
                check_fn=self._vpn_ready if name == _VPN else None,
                default_platforms=tuple(channels),
            )

    def _vpn_ready(self) -> bool:
        return self._lease is not None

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
        return {
            "sent": self._send(turn, message.chat_id, polish(text, name)) is not None
        }

    def _on_post(self, turn: Turn, args: dict[str, Any]) -> Any:
        chat_id = int(args.get("chat_id") or 0)
        if chat_id not in self._journal.groups():
            raise ToolError("unknown chat, use an id from the list of your groups")
        message_id = self._send(turn, chat_id, str(args.get("text") or ""))
        if message_id is not None:
            self._mind.keep(chat_id, noted(args))
        return {"sent": message_id is not None, "message_id": message_id}

    def _on_ask_owner(self, turn: Turn, args: dict[str, Any]) -> Any:
        text, message = str(args.get("question") or "").strip(), turn.message
        if text and is_proxy_question(message):
            title = self._journal.groups().get(message.chat_id) or "the agents' chat"
            text = f"A question from «{title}» by {message.sender_name}:\n{text}"
        owners = sorted(settings.owner_ids)
        return {"sent": bool(owners) and self._send(turn, owners[0], text) is not None}

    def _send(self, turn: Turn, chat_id: int, text: str) -> int | None:
        """The id of the sent message; None when it did not go."""
        # Her thought belongs to the answer alone, but it may slip in here.
        text = read(text).speech
        if not text:
            raise ToolError("text is empty")
        if missing := lost(text):
            raise ToolError(f"nothing sent, cannot attach {', '.join(missing)}")
        future = asyncio.run_coroutine_threadsafe(
            self._outbox.share(chat_id, text), turn.loop
        )
        try:
            return future.result(_SEND_TIMEOUT)
        except TimeoutError:
            future.cancel()
            return None
