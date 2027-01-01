"""The per-turn part of the prompt: the talk, the people, who asks now."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, tzinfo
from html import escape

from ..access.policy import full_access
from ..access.proxy import is_proxy_question
from ..config.owners import is_owner
from ..config.settings import settings
from ..core.messages import ContextMessage
from ..hippocampus.diary import Diary
from ..hippocampus.journal import Journal
from ..occipital.photos import Album
from ..prefrontal.awaited import Awaited
from ..prefrontal.doing import besides
from ..prefrontal.plans import Plans
from ..spinal_cord.inbound import Inbound, addressed, answers_other
from ..temporal.elsewhere import elsewhere
from ..temporal.lines import clean as _clean
from ..temporal.lines import quote as _quote
from ..temporal.lines import stamp
from ..temporal.lines import who as _who
from ..temporal.people import Archive, Person, origin
from ..temporal.talk import Talk, shown
from .notes import FOLLOW_UP, PROXY, SEVERAL

# The sender and the person they reply to; others get the portrait only.
_FULL_CARDS = 2


class TurnContext:
    """Builds the block Hermes appends to the user message of one turn."""

    def __init__(
        self,
        journal: Journal,
        talk: Talk,
        archive: Archive,
        zone: tzinfo,
        album: Album,
        diary: Diary,
        plans: Plans,
        awaited: Awaited,
    ) -> None:
        self._diary = diary
        self._plans = plans
        self._awaited = awaited
        self._journal = journal
        self._talk = talk
        self._archive = archive
        self._zone = zone
        self._album = album

    def build(self, messages: Sequence[Inbound], *, follow_up: bool = False) -> str:
        """``follow_up``: background work for this message has just ended."""
        asked = {item.message_id for item in messages}
        log = self._talk.unread(messages[-1].chat_id, asked)
        return self._block(messages, log, FOLLOW_UP if follow_up else "")

    def glance(self, message: Inbound) -> str:
        """For a short look at one message: what she has not read stays unread."""
        log = self._talk.recent(message.chat_id, {message.message_id})
        return self._block([message], log)

    def beside(self, message: Inbound) -> str:
        """For a chat whose talk Hermes keeps itself: all but that talk."""
        parts = (
            *self._mind(message, []),
            besides(message.chat_id, self._zone),
            self._elsewhere(message),
        )
        return "\n".join(filter(None, parts))

    def _mind(self, message: Inbound, log: list[ContextMessage]) -> tuple[str, ...]:
        """The time, her mood, her plans and the people of this talk."""
        now = datetime.now(self._zone)
        return (
            f"<now>{now:%Y-%m-%d %H:%M, %A}</now>",
            self._diary.on_mind() if settings.reflection else "",
            self._plans.shown_ahead(now.timestamp()) if settings.free_time else "",
            self._memory(message, log) if settings.memory else "",
        )

    def _elsewhere(self, message: Inbound) -> str:
        if not settings.other_chats:
            return ""
        return elsewhere(self._journal, message.chat_id, self._zone)

    def _block(
        self, messages: Sequence[Inbound], log: list[ContextMessage], note: str = ""
    ) -> str:
        message = messages[-1]
        parts = [
            *self._mind(message, log),
            self._groups(message),
            besides(message.chat_id, self._zone),
            self._awaited.shown(message.chat_id),
            f"<chat_log>\n{shown(log, self._zone)}\n</chat_log>",
            self._photos(message),
            self._elsewhere(message),
            PROXY if is_proxy_question(message) else "",
            *map(self._current, messages),
            SEVERAL if len(messages) > 1 else "",
            note,
        ]
        return "\n".join(part for part in parts if part)

    def _current(self, message: Inbound) -> str:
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
            f'sender_is_owner="{owner}" tools="{tools}">{quote}{_clean(message.text)}</current_message>'
        )

    def _photos(self, message: Inbound) -> str:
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

    def _groups(self, message: Inbound) -> str:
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

    def _memory(self, message: Inbound, log: list[ContextMessage]) -> str:
        """Cards of the people in this talk and notes that match the message."""
        ids = [message.sender_id, message.reply_to_sender_id]
        ids += [item.sender_telegram_id for item in reversed(log)]
        folded = message.text.casefold()
        ids += [
            person.user_id
            for person in self._archive.people()
            if any(name.casefold() in folded for name in (person.name, *person.aliases))
        ]
        people = [
            person
            for user_id in dict.fromkeys(ids)
            if user_id and (person := self._archive.person(user_id))
        ]
        lines = [
            self._card(person, message.chat_id, full=index < _FULL_CARDS)
            for index, person in enumerate(people[:8])
        ]
        groups = self._journal.groups()
        lines += [
            f"- [{note.kind}] {escape(note.title)}: {_clean(note.body)}"
            f"{origin(note, message.chat_id, groups)}"
            for note in self._archive.search(message.text, 5)
            if note.user_id is None
        ]
        if not lines:
            return ""
        return "<your_memory>\n{}\n</your_memory>".format("\n".join(lines))

    def _card(self, person: Person, chat_id: int, *, full: bool) -> str:
        names = ", ".join((person.name, *person.aliases))
        text = f"- {escape(names)} (id:{person.user_id}): {_clean(person.portrait)}"
        if not full:
            return text
        groups = self._journal.groups()
        facts = "; ".join(
            f"{_clean(note.body)}{origin(note, chat_id, groups)}"
            for note in self._archive.facts(person.user_id)
        )
        return f"{text} Remembered: {facts or '—'}"
