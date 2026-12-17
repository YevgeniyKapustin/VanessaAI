"""The per-turn part of the prompt: the talk, the people, who asks now."""

from __future__ import annotations

from datetime import datetime, timedelta, tzinfo
from html import escape

from ..config.owners import is_owner
from ..config.settings import settings
from ..core.messages import ContextMessage
from ..humor.memes import Memes
from ..inbound import Inbound
from ..journal import Journal
from ..people import Archive, Person
from ..photos import Album
from ..policy import full_access
from ..proxy import is_proxy_question

_TEXT_LIMIT = 1500
_MAX_AGE = timedelta(hours=3)
# The sender and the person they reply to; others get the portrait only.
_FULL_CARDS = 2
_PROXY = """<proxy_question>
An agent asks the owner, and you answer in your own name on his behalf: «он
решил…», «у него в планах…». Never write as if he sent it. State only what you
know from the log, your memory or a tool. A card id in the question means: check
the real state with your tools, never promise to look later. His own decision or
something you don't know: call vanessa_ask_owner with one short question and say
that you passed it on.
</proxy_question>"""

_FOLLOW_UP = """<follow_up>
You already answered `<current_message>` with a short line. Now the background work
for it has ended, and its result is the message you read. Tell this person the
result as your own finding. It brought nothing new or the person no longer needs
it: `[SILENT]`.
</follow_up>"""


def _clean(text: str) -> str:
    clipped = text if len(text) <= _TEXT_LIMIT else f"{text[:_TEXT_LIMIT]}…"
    return escape(clipped, quote=False)


def _quote(name: str | None, text: str | None) -> str:
    if not text:
        return ""
    return f'<reply_text sender="{escape(name or "you")}">{_clean(text)}</reply_text>'


def _sender_type(message: ContextMessage) -> str:
    if message.role == "assistant":
        return "self"
    return "bot" if (message.sender_name or "").startswith("[бот ") else "human"


def _line(message: ContextMessage, zone: tzinfo) -> str:
    when = (
        f"{message.created_at.astimezone(zone):%d.%m %H:%M}"
        if message.created_at
        else ""
    )
    sender = escape(message.sender_name or "Ванесса")
    quote = _quote(message.reply_to_sender_name, message.reply_to_text)
    if message.role == "reaction":
        return f'<reaction sender="{sender}" time="{when}">{quote}{_clean(message.content)}</reaction>'
    return (
        f'<msg sender="{sender}" sender_type="{_sender_type(message)}" '
        f'time="{when}">{quote}{_clean(message.content)}</msg>'
    )


class TurnContext:
    """Builds the block Hermes appends to the user message of one turn."""

    def __init__(
        self,
        journal: Journal,
        archive: Archive,
        memes: Memes,
        zone: tzinfo,
        album: Album,
    ) -> None:
        self._journal = journal
        self._archive = archive
        self._memes = memes
        self._zone = zone
        self._album = album

    def build(self, message: Inbound, *, follow_up: bool = False) -> str:
        """``follow_up``: background work for this message has just ended."""
        now = datetime.now(self._zone)
        log = [
            item
            for item in self._journal.log(message.chat_id, settings.session_window_size)
            if (not item.id or item.id != message.message_id)
            and (item.created_at is None or now - item.created_at < _MAX_AGE)
        ]
        parts = [
            f"<now>{now:%Y-%m-%d %H:%M, %A}</now>",
            self._memory(message, log),
            self._groups(message),
            "" if message.private else self._memes.offer(message.chat_id, message.text),
            "<chat_log>\n{}\n</chat_log>".format(
                "\n".join(_line(item, self._zone) for item in log) or "(empty)"
            ),
            self._photos(message),
            _PROXY if is_proxy_question(message) else "",
            self._current(message),
            _FOLLOW_UP if follow_up else "",
        ]
        return "\n".join(part for part in parts if part)

    def _current(self, message: Inbound) -> str:
        owner = "yes" if is_owner(message.sender_id) else "no"
        tools = "all" if full_access(message.sender_id) else "limited"
        quote = _quote(message.reply_to_sender_name, message.reply_to_text)
        return (
            f'<current_message sender="{escape(message.sender_name)}" '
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
        """Where the owner can have her write; nobody else sees this list."""
        if not is_owner(message.sender_id):
            return ""
        lines = [
            f"- {chat_id}: {escape(title or 'без названия')}"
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
        lines += [
            f"- [{note.kind}] {escape(note.title)}: {_clean(note.body)}"
            for note in self._archive.search(message.text, message.chat_id, 5)
            if note.user_id is None
        ]
        if not lines:
            return ""
        return "<your_memory>\n{}\n</your_memory>".format("\n".join(lines))

    def _card(self, person: Person, chat_id: int, *, full: bool) -> str:
        names = ", ".join((person.name, *person.aliases))
        text = f"- {escape(names)}: {_clean(person.portrait)}"
        if not full:
            return text
        known = self._archive.facts(person.user_id, chat_id)
        facts = "; ".join(note.body for note in known)
        return f"{text} Facts: {_clean(facts or '—')}{_relation(person)}"


def _relation(person: Person) -> str:
    metrics = person.metrics
    if metrics.trust_score is None:
        return ""
    distance = metrics.distance.value if metrics.distance else "neutral"
    return (
        f" Your relation: trust {metrics.trust_score}/100, "
        f"toxicity {metrics.toxicity or 0}, tone {distance}."
    )
