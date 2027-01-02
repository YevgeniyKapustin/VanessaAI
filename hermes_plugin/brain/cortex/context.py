"""The per-turn part of the prompt: the talk, the people, who asks now."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from html import escape

from ...access.policy import full_access
from ...access.proxy import is_proxy_question
from ...config.owners import is_owner
from ...config.settings import settings
from ...core.messages import ContextMessage
from ...spinal_cord.signal import Signal, addressed, answers_other
from ..brainstem.tone import Tone
from ..hippocampus.journal import Journal
from ..hippocampus.recall import Recall
from ..occipital.photos import Album
from ..prefrontal.doing import besides
from ..temporal.elsewhere import elsewhere
from ..temporal.lines import clean as _clean
from ..temporal.lines import quote as _quote
from ..temporal.lines import stamp
from ..temporal.lines import who as _who
from ..temporal.talk import Talk, shown
from .inside import Inside
from .notes import FOLLOW_UP, PROXY, SEVERAL, SHAPE

# What she may send beside the words or instead of them.
_FORMS = ("sticker", "photo", "voice")


class TurnContext:
    """Builds the block Hermes appends to the user message of one turn."""

    def __init__(
        self,
        journal: Journal,
        talk: Talk,
        recall: Recall,
        album: Album,
        inside: Inside,
    ) -> None:
        self._inside = inside
        self._journal = journal
        self._talk = talk
        self._recall = recall
        self._zone = inside.zone
        self._album = album

    def build(self, messages: Sequence[Signal], *, follow_up: bool = False) -> str:
        """``follow_up``: background work for this message has just ended."""
        asked = {item.message_id for item in messages}
        tone = self._inside.tone()
        log = self._talk.unread(messages[-1].chat_id, asked, tone)
        hers = self._inside.reminded.of(messages)
        notes = (FOLLOW_UP if follow_up else "", SHAPE)
        return self._block(messages, log, hers, *notes, tone=tone, turn=True)

    def glance(self, message: Signal) -> str:
        """For a short look at one message: what she has not read stays unread.

        One without words is no message: only where she is and with whom.
        """
        log = self._talk.recent(message.chat_id, {message.message_id})
        return self._block([message], log, "", tone=self._inside.tone())

    def beside(self, message: Signal) -> str:
        """For a chat whose talk Hermes keeps itself: all but that talk."""
        tone = self._inside.tone()
        parts = (
            *self._mind([message], [], "", tone, turn=True),
            besides(message.chat_id, self._zone),
            self._elsewhere(message, tone),
        )
        return "\n".join(filter(None, parts))

    def _mind(
        self,
        messages: Sequence[Signal],
        log: list[ContextMessage],
        hers: str,
        tone: Tone,
        *,
        turn: bool,
    ) -> tuple[str, ...]:
        """What she brings herself, and what the messages bring back to her."""
        return (
            *self._inside.anywhere(messages, log, tone, turn=turn),
            *self._recall.blocks(messages, log, hers, tone, turn=turn),
        )

    def _elsewhere(self, message: Signal, tone: Tone) -> str:
        if not settings.other_chats:
            return ""
        return elsewhere(
            self._recall.db,
            self._journal,
            message.chat_id,
            message.sender_id,
            self._zone,
            tone,
        )

    def _block(
        self,
        messages: Sequence[Signal],
        log: list[ContextMessage],
        hers: str,
        *notes: str,
        tone: Tone,
        turn: bool = False,
    ) -> str:
        message = messages[-1]
        kind = "private" if message.private else "group"
        parts = [
            *self._mind(messages, log, hers, tone, turn=turn),
            self._groups(message),
            besides(message.chat_id, self._zone),
            *self._inside.here(message.chat_id, tone),
            self._inside.draws(messages, tone, *_FORMS) if turn else "",
            f'<chat_log type="{kind}">\n{shown(log, self._zone)}\n</chat_log>',
            self._photos(message),
            self._elsewhere(message, tone),
            _around(message),
            PROXY if is_proxy_question(message) else "",
            *(self._current(item, turn=turn) for item in messages if item.text),
            SEVERAL if len(messages) > 1 else "",
            *notes,
        ]
        return "\n".join(part for part in parts if part)

    def _current(self, message: Signal, *, turn: bool) -> str:
        # Hermes gives her turn the words and the picture itself, not twice.
        text = message.written if turn and message.written else message.text
        owner = "yes" if is_owner(message.sender_id) else "no"
        tools = "all" if full_access(message.sender_id) else "limited"
        quote = _quote(
            message.reply_to_sender_name,
            message.reply_to_text,
            message.reply_to_sender_id,
        )
        sender = _who(message.sender_name, message.sender_id, default="?")
        other = answers_other(message)
        to_you = "yes" if addressed(message) else "no"
        to = f'to="{escape(other)}"' if other else f'to_you="{to_you}"'
        return (
            f"<current_message {sender} {to} "
            f'time="{stamp(message.sent_at, self._zone)}" '
            f'sender_is_owner="{owner}" tools="{tools}">{quote}{_clean(text)}</current_message>'
        )

    def _photos(self, message: Signal) -> str:
        """Pictures she can send again by number."""
        lines = []
        for photo in self._album.listing(message.chat_id, message.text):
            when = datetime.fromtimestamp(photo.created_at, self._zone)
            shown = ' attached_now="yes"' if photo.shown_now else ""
            lines.append(
                f'<photo number="{photo.id}" sender="{escape(photo.sender_name)}" '
                f'time="{when:%d.%m %H:%M}"{shown}>{_clean(photo.caption)}</photo>'
            )
        return "<photos>\n{}\n</photos>".format("\n".join(lines)) if lines else ""

    def _groups(self, message: Signal) -> str:
        """Where she can write; a guest's turn has no tool for it."""
        if not full_access(message.sender_id):
            return ""
        lines = [
            f"- {chat_id}: {escape(title or 'untitled')}"
            for chat_id, title in self._journal.groups().items()
            if chat_id != message.chat_id
        ]
        return (
            "<your_groups>\n{}\n</your_groups>".format("\n".join(lines))
            if lines
            else ""
        )


def _around(message: Signal) -> str:
    """Where her body is."""
    around = _clean(message.around)
    return f"<around_you>{around}</around_you>" if around else ""
