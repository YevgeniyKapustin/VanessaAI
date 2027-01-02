"""Lines the model adds to a short answer for her alone: ``WORD: <what>``."""

from __future__ import annotations

import re
from functools import cache

# "Nothing, it waits for an OK" is nothing too, «ничего, уже закрыто» as well, but
# «ничего себе» is a feeling and «ничего не вышло» an outcome.
_NOTHING = re.compile(
    r"(?:(?:nothing|none)\b.*|(?:ничего|нет)(?:(?:\s*[.,;:(]|\s+[—–-]).*)?)?",
    re.IGNORECASE,
)
_EDGES = " \t\r\n.*_`<>•—-"
# Several may stand on one line: each ends where the next begins.
# The model joins the two words of one as it likes: «CAME_OUT», «CAME-OUT».
_WORDS = ("FELT", "CAME OUT", "REMINDS", "THOUGHT", "PULLS", "SLIPPED")
_ANY = "|".join(_WORDS).replace(" ", "[ _-]*")
_LENGTH = 120
# What may close a line after its last part.
_TAIL = r"[\s)\]*.,;]*$"
# A lone 1..5 at the very end, whatever stands before it: «, 4», «(4)», «4/5», «- 4».
_STRENGTH = re.compile(
    r"(?:^|(?<=[\s,;:(\[*—–+−-]))(?<!\d[,—–-])([1-5])(?:\s*/\s*5)?" + _TAIL
)
# A sign written right before the number: «-4», «+3». «- 4» is only a dash.
_MARK = re.compile(r"(?:^|(?<=[\s,;:(\[*]))[+−-]$")
# Only set off from the feeling by punctuation or the number: else it is a part of it.
_PLEASANT = re.compile(
    r"(?:^|(?<=[,;:(\[*—–|/\d])|(?<=\s-))[\s*]*"
    r"(unpleasant|pleasant|good|bad|(?:не)?приятн(?:о|ое|ая|ый)|хорош(?:о|ее|ая|ий)|"
    r"плох(?:о|ое|ая|ой))" + _TAIL,
    re.IGNORECASE,
)
_UNPLEASANT = ("unpleasant", "bad", "неприятн", "плох")
_BETTER = re.compile(r"\W*(better|лучше)\b", re.IGNORECASE)
_WORSE = re.compile(r"\W*(worse|хуже)\b", re.IGNORECASE)
_SEPARATORS = " \t,;:([*—–|/-"
_UNSAID = 2


def value(text: str, length: int = _LENGTH) -> str:
    """What stands after a word, in one line; empty for "nothing"."""
    plain = " ".join(text.split()).strip(_EDGES)
    return "" if _NOTHING.fullmatch(plain) else plain[:length]


def split_felt(said: str) -> tuple[str, int, int]:
    """What was said without its number and its «good or bad», how strongly it was,
    1 to 5, and how pleasant: 1, -1 or 0. The two may stand in either order."""
    rest, strength, sign, word = said, 0, 0, ""
    for _ in range(2):
        rest, strength, sign = _number(rest.rstrip(), strength, sign)
        rest, sign, word = _word(rest, sign, word)
    what = rest.rstrip(_SEPARATORS)
    # «good, 3»: the word is all she felt.
    return value(what) if what else word, strength or _UNSAID, sign


def _number(rest: str, strength: int, sign: int) -> tuple[str, int, int]:
    found = None if strength else _STRENGTH.search(rest)
    if found is None:
        return rest, strength, sign
    before = rest[: found.start()]
    mark = _MARK.search(before)
    if mark is None:
        return before, int(found[1]), sign
    return before[:-1], int(found[1]), sign or (1 if mark[0] == "+" else -1)


def _word(rest: str, sign: int, word: str) -> tuple[str, int, str]:
    found = None if word else _PLEASANT.search(rest.rstrip(_SEPARATORS))
    if found is None:
        return rest, sign, word
    word = found[1]
    bad = word.lower().startswith(_UNPLEASANT)
    return rest[: found.start()], -1 if bad else 1, word


def leading_sign(what: str) -> int:
    """How it came out by the word the line begins with: better or worse."""
    return bool(_BETTER.match(what)) - bool(_WORSE.match(what))


def take_line(answer: str, word: str, length: int = _LENGTH) -> tuple[str, str]:
    """The answer without its line on ``word``, and what that line says."""
    line = _line(word)
    found = line.search(answer)
    if found is None:
        return answer, ""
    return line.sub("", answer).strip(), value(found[1], length)


@cache
def _line(word: str) -> re.Pattern[str]:
    """On a line of its own in any case, in the middle of a line only in capitals:
    a line of hers that goes to the chat must not carry it along. A list under it
    is a part of it."""
    after = rf"[ \t*`]*\b(?:{_ANY})[ \t*`]*:"
    word = word.replace(" ", "[ _-]*")
    return re.compile(
        rf"(?:^[ \t*`>\d.)-]*(?i:{word})|[ \t*`]*\b{word})[ \t*`]*:"
        rf"(.*?(?:\n[ \t]*[-•][ \t].*?)*)(?={after}|$)",
        re.MULTILINE,
    )
