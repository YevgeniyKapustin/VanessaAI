"""What stays of a day: what her night went over and kept.

A person wakes up with what yesterday left. Hers is the final answer of the night
(``hypothalamus/sleep.md``): what she writes anew stays on her mind, what she does
not leaves it, and an older day comes back when something reminds her of it.
"""

from __future__ import annotations

import re
import time
from html import escape
from typing import Any

from ...db import Database
from .cues import Cues, best
from .traces import block

# The tag ends our own prompt: a job that only quotes it leaves no day.
_NIGHT = re.compile(
    r'<your_day date="(\d{4}-\d\d-\d\d)">(?:(?!<your_day).)*</your_day>\s*\Z', re.DOTALL
)
_NOTHING = frozenset({"", "nothing", "[silent]"})
_FAILED = "[CRON_FAILURE]"
# Of what is on her mind, and of one line that comes back.
_ROOM, _LINE = 1500, 250
_BACK = 2


class Days:
    def __init__(self, db: Database) -> None:
        self._db = db

    def register(self, ctx: Any) -> None:
        ctx.register_hook("post_llm_call", self.keep)

    def keep(
        self,
        *,
        platform: str = "",
        user_message: Any = "",
        assistant_response: Any = "",
        **_: Any,
    ) -> None:
        """The night's final answer. A turn that failed changes nothing."""
        night = _NIGHT.search(str(user_message or "")) if platform == "cron" else None
        answer = str(assistant_response or "").strip()
        if night is None or failed(answer):
            return
        nothing = answer.strip("`\"'.").lower() in _NOTHING
        self._db.write(
            # A second sleep of one date adds to it, the newest first.
            "INSERT INTO days VALUES (?, ?, ?) ON CONFLICT(day) DO UPDATE SET "
            "what = trim(excluded.what || char(10) || what, char(10)), at = excluded.at",
            night[1],
            "" if nothing else answer,
            time.time(),
        )

    def on_mind(self) -> str:
        rows = self._db.rows("SELECT what FROM days ORDER BY day DESC LIMIT 1")
        text = escape(rows[0][0][:_ROOM], quote=False) if rows else ""
        return block(
            "on_your_mind",
            "What your last night left of your days, in your own words.",
            text,
        )

    def reminded(self, wanted: Cues) -> str:
        """Lines of the days before the last one that answer to the cues."""
        rows = self._db.rows("SELECT day, what FROM days ORDER BY day DESC")[1:]
        lines = [
            (day, line.strip()[:_LINE])
            for day, what in rows
            for line in what.splitlines()
            if line.strip()
        ]
        found = best(wanted, [line for _, line in lines])[:_BACK]
        return "\n".join(
            f"- {day}: {escape(line, quote=False)}"
            for day, line in (lines[number] for number in found)
        )


def failed(answer: str) -> bool:
    """Hermes puts its own notice in the place of an answer that never came."""
    from agent.turn_explainers import is_turn_explainer_reply

    return answer.startswith(_FAILED) or is_turn_explainer_reply(answer)
