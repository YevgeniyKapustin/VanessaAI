"""Lines the model adds to a short answer for her alone: ``WORD: <what>``."""

from __future__ import annotations

import re
from functools import cache

# "Nothing, it waits for an OK" is nothing too, and «ничего себе» is a feeling.
_NOTHING = re.compile(r"(?:(?:nothing|none)\b.*|ничего|нет)?", re.IGNORECASE)
_EDGES = " \t\r\n.*_`<>•—-"
# Several may stand on one line: each ends where the next begins.
_WORDS = ("FELT", "CAME OUT", "REMINDS", "THOUGHT", "PULLS")
_LENGTH = 120
# A lone 1..5 at the very end, whatever stands before it: «, 4», «(4)», «4/5», «- 4».
_STRENGTH = re.compile(
    r"(?:^|(?<=[\s,;:(\[*—–-]))(?<!\d[,—–-])([1-5])(?:\s*/\s*5)?[\s)\]*.,;]*$"
)
_UNSAID = 2


def value(text: str, length: int = _LENGTH) -> str:
    """What stands after a word, in one line; empty for "nothing"."""
    plain = " ".join(text.split()).strip(_EDGES)
    return "" if _NOTHING.fullmatch(plain) else plain[:length]


def split_strength(said: str) -> tuple[str, int]:
    """What was said without the number at its end, and how strongly: 1 to 5."""
    found = _STRENGTH.search(said)
    if found is None:
        return said, _UNSAID
    return value(said[: found.start()].rstrip(" ,;:([*—–-")), int(found[1])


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
    after = rf"[ \t*`]*\b(?:{'|'.join(_WORDS)})[ \t*]*:"
    return re.compile(
        rf"(?:^[ \t*`>\d.)-]*(?i:{word})|[ \t*`]*\b{word})[ \t*]*:"
        rf"(.*?(?:\n[ \t]*[-•][ \t].*?)*)(?={after}|$)",
        re.MULTILINE,
    )
