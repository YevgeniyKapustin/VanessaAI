"""Her tools in free time: say something anywhere, change her mind, plan the next."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

from ...cortex.inside import Inside
from ...hippocampus.journal import Journal
from ...prefrontal.doing import in_chat
from ...prefrontal.mind_notes import FIELDS, REQUIRED, noted
from ...spinal_cord.attach import lost
from ...spinal_cord.reach import only_answers
from .unsaid import Unsaid

logger = logging.getLogger(__name__)

_SCHEMAS: dict[str, dict[str, Any]] = {
    "vanessa_say": {
        "description": (
            "Write a message to one of your chats, as yourself. It is a chat "
            "message like your replies there: short, an empty line starts the "
            "next message."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "chat_id": {"type": "integer", "description": "Id from <your_chats>."},
                "text": {"type": "string", "description": "The whole message."},
                "expect": {
                    "type": "string",
                    "description": "What you think will come of it. Only for you.",
                },
                **FIELDS,
            },
            "required": ["chat_id", "text", "expect", *REQUIRED],
        },
    },
    "vanessa_mind": {
        "description": (
            "Change what you have in mind about one of your chats, when it is done "
            "or you think otherwise. Nobody sees it."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "chat_id": {"type": "integer", "description": "Id from <your_chats>."},
                **FIELDS,
            },
            "required": ["chat_id", *REQUIRED],
        },
    },
    "vanessa_free_time": {
        "description": (
            "Plan a free time for something you mean to do then, for yourself or "
            "a chore. Free time comes only at a moment you have planned."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "at": {"type": "string", "description": "Local time YYYY-MM-DD HH:MM."},
                "about": {"type": "string", "description": "What you mean to do."},
            },
            "required": ["at", "about"],
        },
    },
}


class FreeTools:
    def __init__(
        self,
        inside: Inside,
        journal: Journal,
        unsaid: Unsaid,
    ) -> None:
        self._inside = inside
        self._journal = journal
        self._unsaid = unsaid
        self._zone = inside.zone

    def register(self, ctx: Any) -> None:
        handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "vanessa_say": self._say,
            "vanessa_mind": self._mind,
            "vanessa_free_time": self._next,
        }
        for name, handler in handlers.items():
            ctx.register_tool(
                name=name,
                toolset="vanessa_free",
                schema={"name": name, **_SCHEMAS[name]},
                handler=as_tool(handler),
                default_platforms=("cron",),
            )

    def _say(self, args: dict[str, Any]) -> Any:
        chat_id, text = int(args.get("chat_id") or 0), str(args.get("text") or "")
        self._check(chat_id)
        if not text.strip():
            raise ValueError("nothing to send")
        if missing := lost(text):
            raise ValueError(f"nothing sent, cannot attach {', '.join(missing)}")
        expected = " ".join(str(args.get("expect") or "").split())
        self._unsaid.put(chat_id, text.strip(), expected)
        self._keep(chat_id, args)
        now = in_chat(chat_id, self._zone)
        return {"sent": True} | ({"right_now": now} if now else {})

    def _mind(self, args: dict[str, Any]) -> Any:
        chat_id = int(args.get("chat_id") or 0)
        self._check(chat_id)
        self._keep(chat_id, args)
        return {"now": self._inside.mind.lines(chat_id)}

    def _keep(self, chat_id: int, args: dict[str, Any]) -> None:
        self._inside.mind.keep(chat_id, noted(args))

    def _check(self, chat_id: int) -> None:
        known = {*self._journal.groups(), *self._journal.active_chats(0, besides=0)}
        if chat_id not in known:
            raise ValueError("unknown chat, use an id from <your_chats>")
        if only_answers(chat_id):
            raise ValueError("not sent: in this chat you can only answer")

    def _next(self, args: dict[str, Any]) -> Any:
        moment = datetime.fromisoformat(str(args.get("at") or "").strip())
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=self._zone)
        about = str(args.get("about") or "").strip()
        if not about:
            raise ValueError("say what you mean to do")
        self._inside.plans.add(moment.timestamp(), about)
        return {"planned": f"{moment:%Y-%m-%d %H:%M}"}


def as_tool(handler: Callable[[dict[str, Any]], Any]) -> Callable[..., str]:
    def run(args: dict[str, Any], **_: Any) -> str:
        try:
            result = handler(args or {})
        except ValueError as exc:
            result = {"error": str(exc)}
        return json.dumps(result, ensure_ascii=False)

    return run
