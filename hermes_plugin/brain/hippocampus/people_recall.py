"""Who and what of her notes comes to mind with these messages."""

from __future__ import annotations

from collections.abc import Sequence

from ...core.messages import ContextMessage
from ...spinal_cord.signal import Signal
from ..brainstem.tone import Tone
from ..temporal.people import Archive, Note, Person
from ..temporal.people.cards import card, note_line
from ..temporal.people.named import named
from .cues import cues, said
from .forgetting import comes

_PEOPLE = 8
# The sender and the person they reply to, and anybody they speak of.
_FIRST, _FULL_CARDS = 2, 4
# Notes, and as many facts, that come by themselves: rested, and hardly awake.
_NOTES = (5, 2)
_FACTS = 8

# The people of this talk, and whether each one's card has the facts.
type _Cards = list[tuple[Person, list[Note] | None]]


def known(
    archive: Archive,
    groups: dict[int, str],
    messages: Sequence[Signal],
    log: list[ContextMessage],
    hers: str,
    tone: Tone,
    *,
    turn: bool,
) -> str:
    """Cards of the people in this talk and notes that the messages touch."""
    here = messages[-1].chat_id
    cards = _cards(archive, messages, log, hers)
    lines = [card(person, facts, here, groups) for person, facts in cards]
    shown = {note.id for _, facts in cards for note in facts or ()}
    found = archive.ranked(cues(said(messages), hers))
    most = tone.room(*_NOTES)
    notes = [note for note in found if note.user_id is None][:most]
    facts = [note for note in found if note.user_id and note.id not in shown]
    if turn:
        # What the words touched grows, not what only stands on a card.
        came = [note for note in found if note.id in shown]
        came += notes + facts[:most]
        archive.recalled(note.id for note in came)
    names = {person.user_id: person.name for person in archive.people()}
    lines += [note_line(note, "", here, groups) for note in notes]
    lines += [
        note_line(note, names.get(note.user_id, "?"), here, groups)
        for note in facts[:most]
    ]
    if not lines:
        return ""
    return "<your_memory>\n{}\n</your_memory>".format("\n".join(lines))


def _cards(
    archive: Archive,
    messages: Sequence[Signal],
    log: list[ContextMessage],
    hers: str,
) -> _Cards:
    """The sender first, then whom they answer, whom they name, those of the log."""
    spoken = named(archive.people(), f"{said(messages)} {hers}")
    of_them = {person.user_id for person in spoken}
    newest = list(reversed(messages))
    ids = [item.sender_id for item in newest]
    ids += [item.reply_to_sender_id for item in newest]
    ids += [person.user_id for person in spoken]
    ids += [item.sender_id for item in reversed(log)]
    people = [
        person
        for user_id in dict.fromkeys(ids)
        if user_id and (person := archive.person(user_id))
    ][:_PEOPLE]
    full = [
        person.user_id
        for index, person in enumerate(people)
        if index < _FIRST or person.user_id in of_them
    ][:_FULL_CARDS]
    return [
        (person, _held(archive, person.user_id) if person.user_id in full else None)
        for person in people
    ]


def _held(archive: Archive, user_id: int) -> list[Note]:
    """The facts of a card: the best held of those she has not forgotten."""
    return [note for note in archive.facts(user_id, _FACTS) if comes(note.held)]
