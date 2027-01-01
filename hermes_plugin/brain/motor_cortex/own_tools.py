"""Her tools when she does something by herself: say anywhere, change her mind."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

from ...spinal_cord.reach import only_answers
from ..broca.speech import Speech
from ..broca.unsaid import Unsaid
from ..cortex.inside import Inside
from ..hippocampus.journal import Journal
from ..prefrontal.doing import in_chat
from ..prefrontal.mind_notes import FIELDS, REQUIRED, noted

logger = logging.getLogger(__name__)

_SCHEMAS: dict[str, dict[str, Any]] = {
    "vanessa_say": {
        "description": (
            "Say something in one of your chats. You give the point, your voice "
            "finds the words."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "chat_id": {"type": "integer", "description": "Id from <your_chats>."},
                "text": {"type": "string", "description": "What you want to say."},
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
            "Add to what you have in mind about one of your chats, change it or mark "
            "it done. Nobody sees it."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "chat_id": {
                    "type": "integer",
                    "description": "Id from <your_chats>, or 0: what is for yourself.",
                },
                **FIELDS,
            },
            "required": ["chat_id", *REQUIRED],
        },
    },
}


class OwnTools:
    def __init__(
        self,
        inside: Inside,
        journal: Journal,
        unsaid: Unsaid,
        speech: Speech,
    ) -> None:
        self._inside = inside
        self._speech = speech
        self._journal = journal
        self._unsaid = unsaid
        self._zone = inside.zone

    def register(self, ctx: Any) -> None:
        handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "vanessa_say": self._say,
            "vanessa_mind": self._mind,
        }
        for name, handler in handlers.items():
            ctx.register_tool(
                name=name,
                toolset="vanessa_own",
                schema={"name": name, **_SCHEMAS[name]},
                handler=as_tool(handler),
                default_platforms=("cron",),
            )

    def _say(self, args: dict[str, Any]) -> Any:
        chat_id = int(args.get("chat_id") or 0)
        self._check(chat_id)
        text = self._speech.message(str(args.get("text") or ""), chat_id)
        expected = " ".join(str(args.get("expect") or "").split())
        self._unsaid.put(chat_id, text, expected)
        self._keep(chat_id, args)
        now = in_chat(chat_id, self._zone)
        return {"sent": True, "said": text} | ({"right_now": now} if now else {})

    def _mind(self, args: dict[str, Any]) -> Any:
        chat_id = int(args.get("chat_id") or 0)
        if chat_id:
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


def as_tool(handler: Callable[[dict[str, Any]], Any]) -> Callable[..., str]:
    def run(args: dict[str, Any], **_: Any) -> str:
        try:
            result = handler(args or {})
        except ValueError as exc:
            result = {"error": str(exc)}
        return json.dumps(result, ensure_ascii=False)

    return run
