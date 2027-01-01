"""The words that open the lines of her thought, and where they stand in an answer."""

from __future__ import annotations

import re
from itertools import count

from ...core.code_fences import FENCED_CODE

POINT = "point"
# She writes to people in Russian, and the model sometimes translates the words.
_WORDS = {
    "DOING": "doing",
    "ДЕЛО": "doing",
    "LEFT": "left",
    "ОСТАЛОСЬ": "left",
    "MEAN TO": "ahead",
    "ЗАДУМАЛА": "ahead",
    "WHEN": "when",
    "КОГДА": "when",
    "WAITING FOR": "waiting",
    "ЖДУ": "waiting",
    "DONE": "done",
    "СДЕЛАНО": "done",
    "SAY": POINT,
    "ГОВОРЮ": POINT,
}
# The model joins two words as it likes: «MEAN_TO», «MEAN-TO».
_JOINT = re.compile(r"[ _-]+")
_ANY = "|".join(_WORDS).replace(" ", _JOINT.pattern)
_SEVERAL = 2
_GLUES = len(set(_WORDS.values())) - 1
# There may be several such lines in one thought.
_REPEATED = frozenset({"ahead", "when", "waiting"})
# The word may be bold, stand in a list or have the number of its item in front.
_LABEL = (
    r"^[ \t]*(?:[-•>#]+[ \t]*|\d+[.)][ \t]*)?(?:#(?P<number>\d{1,9})\.?[ \t]+)?"
    r"(?P<mark>\*\*|__|`)?(?:#(?P<inner>\d{1,9})\.?[ \t]+)?"
    rf"(?P<word>{_ANY})(?(mark)(?:(?P=mark)[ \t]*:|:[ \t]*(?P=mark))|[ \t]*:)[ \t]*"
)
_STRICT = re.compile(_LABEL, re.MULTILINE)
LINE = re.compile(rf"{_LABEL}(?P<rest>.*)$", re.MULTILINE)
# "Left: …" in the middle of a talk is talk; at the very beginning it is the shape.
_LOOSE = re.compile(_LABEL, re.MULTILINE | re.IGNORECASE)
# The number of an item stays with its word.
_APART = "".join(
    rf"(?<!#\d{{{digits}}})(?<!#\d{{{digits}}}\.)" for digits in range(1, 10)
)
_REF = r"(?:#\d{1,9}\.?[ \t]+)?"
# Several on one line: each gets its own. The number of a list stays with its word.
_GLUED = re.compile(
    rf"(?<=\S)(?<!^\d[.)])(?<!^[-•>#]){_APART}[ \t(]+"
    rf"(?={_REF}(?:\*\*|__|`)?{_REF}(?:{_ANY})(?:\*\*|__|`)?[ \t]*:)",
    re.MULTILINE,
)
_WORD = re.compile(rf"\b({_ANY})(?:\*\*|__|`)?[ \t]*:")
_SAID = re.compile(r"\b(?:SAY|ГОВОРЮ)(?:\*\*|__|`)?[ \t]*:")


def opened(text: str) -> tuple[str, list[re.Match[str]]]:
    """The text, each word on its own line, and where the words stand in it."""
    text, label = _split(text)
    return text, [mark for mark in label.finditer(text) if not _in_code(text, mark)]


def kind(mark: re.Match[str]) -> str:
    return _WORDS[_JOINT.sub(" ", mark["word"].upper())]


def number(mark: re.Match[str]) -> int:
    return int(mark["number"] or mark["inner"] or 0)


def once(text: str, marks: list[re.Match[str]]) -> list[re.Match[str]]:
    """Up to where another thought begins, in an answer without SAY."""
    seen: set[str] = set()
    for index, mark in enumerate(marks):
        if kind(mark) in seen and _another(text, marks[index - 1], mark):
            return marks[:index]
        seen.add(kind(mark))
    return marks


def _another(text: str, before: re.Match[str], mark: re.Match[str]) -> bool:
    """A word come again. One more of its kind goes right after the line before."""
    if kind(mark) not in _REPEATED:
        return True
    between = text[before.end() : mark.start()].splitlines()
    return sum(bool(line.strip()) for line in between) > 1


def _split(text: str) -> tuple[str, re.Pattern[str]]:
    bare = re.sub(r"^```\w*\s*\n", "", text)
    if _LOOSE.match(bare):
        return _unglued(bare, _GLUES), _LOOSE
    # Something stands before the thought. One such word alone may be talk.
    if len(set(_WORD.findall(FENCED_CODE.sub("", text)))) < _SEVERAL:
        return text, _STRICT
    return _unglued(text, _GLUES + 1), _STRICT


def _unglued(text: str, limit: int) -> str:
    """All of the thought before SAY; after it only a few, there they may be talk."""
    said = _SAID.search(text)
    head = said.start() if said else len(text)
    order = count(1)

    def split(gap: re.Match[str]) -> str:
        return "\n" if next(order) <= limit or gap.start() < head else gap[0]

    return _GLUED.sub(split, text)


def _in_code(text: str, mark: re.Match[str]) -> bool:
    return any(
        code.start() < mark.start() < code.end() for code in FENCED_CODE.finditer(text)
    )
