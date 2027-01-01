"""Who is spoken of: a name in any of its cases."""

from __future__ import annotations

from ...hippocampus.stems import COMMON, stem, words
from .archive import Person

# A name may be as short as «Ия», so more of the word is its ending.
_KEEP = 2


def named(people: list[Person], text: str) -> list[Person]:
    """Those whose name, or one of the words of it, stands in the text."""
    said = _stems(text)
    return [person for person in people if said & _names(person)]


def _names(person: Person) -> set[str]:
    return _stems(" ".join((person.name, *person.aliases))) - {"bot"}


def _stems(text: str) -> set[str]:
    return {
        stem(word, _KEEP)
        for word in words(text)
        if len(word) >= _KEEP and word not in COMMON
    }
