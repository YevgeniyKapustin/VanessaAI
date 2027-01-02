"""What a thought pulls her to do: her full agent turn, by herself.

It is a one-time Hermes cron job with every tool. Its final answer is seen by
nobody: it is what she holds in mind for herself, under the chat number 0.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ...db import Database
from ...spinal_cord.signal import Signal
from ..basal_ganglia import habits
from ..brainstem.tone import Tone
from ..broca.visible import visible
from ..cortex.inside import Inside
from ..hippocampus.days import failed
from ..hippocampus.journal import Journal
from ..hippocampus.recall import Recall
from ..prefrontal.doing import still_running
from ..prefrontal.thought import read, told
from ..temporal.elsewhere import elsewhere
from .chats import OWN, your_chats
from .initiative.situation import Situation
from .piece import Piece
from .unread import mark_read

logger = logging.getLogger(__name__)

_TEXT = Path(__file__).with_name("own.md").read_text(encoding="utf-8").strip()
# The last line of it ends our own prompt: a job that only quotes it keeps nothing.
_END = _TEXT.rsplit("\n", 1)[-1]
# The job fires on the next cron tick after this.
_SOON = timedelta(minutes=1)
# No message brought the thought: it is recalled for as nobody's.
_NOBODY = Signal(chat_id=0, private=True, sender_id=0, sender_name="", text="")


class OwnTurn:
    def __init__(
        self,
        db: Database,
        journal: Journal,
        inside: Inside,
        recall: Recall,
        situation: Situation,
    ) -> None:
        self._db = db
        self._journal = journal
        self._inside = inside
        self._recall = recall
        self._situation = situation
        self._zone = inside.zone

    def register(self, ctx: Any) -> None:
        ctx.register_hook("post_llm_call", self.keep)

    def start(
        self,
        thought: str,
        pull: str,
        at_it: str,
        now: float,
        missed: tuple[Piece, ...] = (),
    ) -> None:
        """``missed``: unread messages that came to her with the thought."""
        from cron.plugin_api import ensure_named_job

        moment = datetime.now(UTC) + _SOON
        local = f"{datetime.now(self._zone):%A %Y-%m-%d %H:%M}"
        tone = self._inside.tone()
        recalled = self._recall.blocks([_NOBODY], [], thought, tone, turn=True)
        inside = (self._inside.alone(now), at_it, *recalled)
        chats = (self._listing(now, tone), still_running())
        chats += (elsewhere(self._db, self._journal, 0, 0, self._zone, tone),)
        chats += tuple(f"<not_read_yet>\n{one.text}\n</not_read_yet>" for one in missed)
        prompt = _TEXT.replace("{now}", local).replace("{pull}", pull)
        prompt = prompt.replace("{thought}", thought)
        prompt = prompt.replace("{inside}", "\n".join(filter(None, inside)))
        ensure_named_job(
            f"{OWN}-{moment:%Y%m%d%H%M%S}",
            prompt=visible(prompt.replace("{chats}", "\n".join(filter(None, chats)))),
            schedule=moment.isoformat(timespec="seconds"),
            repeat=1,
            deliver="local",
        )
        for one in missed:
            mark_read(self._db, one.chat)
        logger.info("own: she goes after a thought")

    def keep(
        self,
        *,
        platform: str = "",
        user_message: Any = "",
        assistant_response: Any = "",
        **_: Any,
    ) -> None:
        """``post_llm_call``: what she goes on with and what came of it. A failed turn
        changes nothing she holds: to her it came to nothing."""
        own = platform == "cron" and str(user_message or "").rstrip().endswith(_END)
        answer = str(assistant_response or "").strip()
        if own and not failed(answer):
            self._inside.mind.keep(0, read(answer))
            self._inside.stream.ended(told(answer))

    def _listing(self, now: float, tone: Tone) -> str:
        lines = []
        for chat_id, about in your_chats(self._db, self._journal).items():
            lines.append(f"- {chat_id}: {about}")
            lines += [
                f"  - you wrote there on your own {own}"
                for own in self._situation.own(chat_id, now)
            ]
            pull = habits.lean(self._db, "first", chat_id, tone)
            if draws := habits.words("first", pull):
                lines.append(f"  - {draws}")
            held = self._inside.mind.lines(chat_id, tone)
            lines += [f"  - {one}" for one in held]
        return "<your_chats>\n{}\n</your_chats>".format("\n".join(lines))
