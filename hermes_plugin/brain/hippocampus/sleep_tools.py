"""Her tools for the night: read the day back, rethink the people in it."""

from __future__ import annotations

from collections.abc import Callable
from datetime import tzinfo
from typing import Any

from ...db import Database
from ..amygdala import attitude
from ..cingulate.chats import your_chats
from ..hypothalamus.night import SINCE
from ..motor_cortex.own_tools import as_tool
from ..prefrontal.doing import in_chat
from ..temporal.people import PERSONAL, Archive, Person
from ..temporal.people.accounts import accounts, join
from .journal import Journal
from .sleep_schemas import SCHEMAS

_DAY_LIMIT = 400


class SleepTools:
    def __init__(
        self, db: Database, journal: Journal, archive: Archive, zone: tzinfo
    ) -> None:
        self._db = db
        self._journal = journal
        self._archive = archive
        self._zone = zone

    def register(self, ctx: Any) -> None:
        handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "vanessa_day": self._day,
            "vanessa_people": self._people,
        }
        for name, handler in handlers.items():
            ctx.register_tool(
                name=name,
                toolset="vanessa_sleep",
                schema={"name": name, **SCHEMAS[name]},
                handler=as_tool(handler),
                default_platforms=("cron",),
            )

    def _day(self, args: dict[str, Any]) -> Any:
        chat_id = self._chat(args)
        _, talk = self._journal.since(chat_id, self._db.mark(SINCE) or 0)
        lines = []
        for item in talk[-_DAY_LIMIT:]:
            moment = item.created_at
            when = f"{moment.astimezone(self._zone):%d.%m %H:%M}" if moment else ""
            who = (
                "you"
                if item.role == "assistant"
                else f"{item.sender_name} (id:{item.sender_id})"
            )
            lines.append(f"[{when}] {who}: {item.content}")
        now = in_chat(chat_id, self._zone)
        return {"talk": "\n".join(lines) or "nothing was said"} | (
            {"right_now": now} if now else {}
        )

    def _people(self, args: dict[str, Any]) -> Any:
        actions: dict[str, Callable[[dict[str, Any]], Any]] = {
            "people": self._everybody,
            "person": self._person,
            "portrait": self._portrait,
            "note": self._note,
            "forget": self._forget,
            "same": self._same,
        }
        action = actions.get(str(args.get("action") or ""))
        if action is None:
            raise ValueError("unknown action")
        return action(args)

    def _everybody(self, _args: dict[str, Any]) -> Any:
        return [
            {"user_id": p.user_id, "name": p.name, "portrait": p.portrait}
            | _feeling(p)
            | self._others(p)
            for p in self._archive.people()
        ]

    def _person(self, args: dict[str, Any]) -> Any:
        person = self._known(args)
        notes = self._archive.facts(person.user_id)
        return (
            {
                "name": person.name,
                "also_called": list(person.aliases),
                "portrait": person.portrait,
                "notes": [
                    {"id": n.id, "kind": n.kind, "text": n.body, "chat_id": n.chat_id}
                    for n in notes
                ],
            }
            | _feeling(person)
            | self._others(person)
        )

    def _others(self, person: Person) -> dict[str, list[int]]:
        """The same one by other accounts."""
        found = accounts(self._db, person.user_id)
        others = [number for number in found if number != person.user_id]
        return {"also_writes_as": others} if others else {}

    def _same(self, args: dict[str, Any]) -> Any:
        other = self._known({"user_id": args.get("other_id")})
        join(self._db, self._known(args).user_id, other.user_id)
        return {"saved": True}

    def _portrait(self, args: dict[str, Any]) -> Any:
        person = self._known(args)
        self._archive.update(person.user_id, portrait=str(args.get("text") or ""))
        return {"saved": True}

    def _forget(self, args: dict[str, Any]) -> Any:
        return {"forgotten": self._archive.forget(int(args.get("id") or 0))}

    def _known(self, args: dict[str, Any]) -> Person:
        person = self._archive.person(int(args.get("user_id") or 0))
        if person is None:
            raise ValueError("unknown person, see action people")
        return person

    def _note(self, args: dict[str, Any]) -> Any:
        kind = str(args.get("kind") or "")
        about = self._known(args).user_id if kind in PERSONAL else None
        saved = self._archive.add(
            kind,
            str(args.get("text") or ""),
            chat_id=self._chat(args),
            user_id=about,
            title=str(args.get("title") or ""),
        )
        return {"saved": saved}

    def _chat(self, args: dict[str, Any]) -> int:
        chat_id = int(args.get("chat_id") or 0)
        if chat_id not in your_chats(self._db, self._journal):
            raise ValueError("unknown chat, use an id from <your_chats>")
        return chat_id


def _feeling(person: Person) -> dict[str, str]:
    """Her portrait stays hers, what she feels stands beside it."""
    found = attitude.words(person.warmth)
    return {"you_feel": found} if found else {}
