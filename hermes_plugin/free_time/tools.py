"""Her tools in free time: say something anywhere, pick the next free time."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from datetime import datetime, tzinfo
from typing import Any

from ..initiative import InitiativeLog
from ..journal import Journal
from ..outbox import Outbox
from .clock import FreeTime

logger = logging.getLogger(__name__)

_SEND_TIMEOUT = 20.0
_SCHEMAS: dict[str, dict[str, Any]] = {
    "vanessa_say": {
        "description": "Write a message to one of your chats, as yourself.",
        "parameters": {
            "type": "object",
            "properties": {
                "chat_id": {"type": "integer", "description": "Id from <your_chats>."},
                "text": {"type": "string", "description": "The whole message."},
            },
            "required": ["chat_id", "text"],
        },
    },
    "vanessa_free_time": {
        "description": "Set when your next free time begins.",
        "parameters": {
            "type": "object",
            "properties": {
                "at": {"type": "string", "description": "Local time YYYY-MM-DD HH:MM."}
            },
            "required": ["at"],
        },
    },
}


class FreeTools:
    def __init__(
        self,
        clock: FreeTime,
        journal: Journal,
        outbox: Outbox,
        log: InitiativeLog,
        zone: tzinfo,
    ) -> None:
        self._clock = clock
        self._journal = journal
        self._outbox = outbox
        self._log = log
        self._zone = zone

    def register(self, ctx: Any) -> None:
        handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "vanessa_say": self._say,
            "vanessa_free_time": self._next,
        }
        for name, handler in handlers.items():
            ctx.register_tool(
                name=name,
                toolset="vanessa_free",
                schema={"name": name, **_SCHEMAS[name]},
                handler=_wrap(handler),
                default_platforms=("cron",),
            )

    def _say(self, args: dict[str, Any]) -> Any:
        chat_id, text = int(args.get("chat_id") or 0), str(args.get("text") or "")
        known = {*self._journal.groups(), *self._journal.active_chats(0, besides=0)}
        if chat_id not in known:
            raise ValueError("unknown chat, use an id from <your_chats>")
        if not text.strip() or self._clock.loop is None:
            raise ValueError("nothing to send" if not text.strip() else "not ready")
        future = asyncio.run_coroutine_threadsafe(
            self._outbox.post(chat_id, text.strip()), self._clock.loop
        )
        message_id = future.result(_SEND_TIMEOUT)
        if message_id is not None:
            self._log.record(chat_id, "free_time", message_id)
        return {"sent": message_id is not None}

    def _next(self, args: dict[str, Any]) -> Any:
        moment = datetime.fromisoformat(str(args.get("at") or "").strip())
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=self._zone)
        self._clock.plan(moment.timestamp())
        return {"next_free_time": f"{moment:%Y-%m-%d %H:%M}"}


def _wrap(handler: Callable[[dict[str, Any]], Any]) -> Callable[..., str]:
    def run(args: dict[str, Any], **_: Any) -> str:
        try:
            result = handler(args or {})
        except (ValueError, TimeoutError) as exc:
            result = {"error": str(exc)}
        return json.dumps(result, ensure_ascii=False)

    return run
