"""What of her answer is said aloud, sentence by sentence, while it is still written.

The answer is a decision with lines of its own for her body and her feelings
(``basal_ganglia/live.md``): none of them may be heard.
"""

from __future__ import annotations

import re
from typing import Any

# What is shorter goes together with the next sentence: a voice needs a phrase.
_SHORTEST = 8
_EDGES = ' "«»—-\n'
# Till its first word is there, nobody knows what a line is.
_BEGUN = re.compile(r"\W*\w+\W")
_SAY = re.compile(r"\W*SAY\b[\s.,:;!*—–-]*")
_INSIDE = r"(?:FELT|CAME[ _-]*OUT|REMINDS|THOUGHT|PULLS|SLIPPED)"
_SILENT = re.compile(
    rf"\W*(?:(?:PASS|REACT|SPEAK|MORE|DO)\b|{_INSIDE}\b|(?i:{_INSIDE})[ \t*`]*:)"
)
# One may also stand behind her words in the same line, or has only begun there.
_BEHIND = re.compile(rf"[ \t*`]*\b{_INSIDE}[ \t*`]*:.*", re.DOTALL)
_HALF = re.compile(r"[ \t*`]*\b[A-Z][A-Z _-]*[ \t*`]*$")


class Flow:
    def __init__(self) -> None:
        from speech.synthesis.streaming import SentenceChunker

        self._sentences: Any = SentenceChunker(min_len=_SHORTEST)
        # The line that is being written, and how much of it has gone to her mouth.
        self._line, self._given = "", 0

    def feed(self, piece: str) -> list[str]:
        """The sentences that are whole now."""
        ready: list[str] = []
        for part in piece.replace("`", "").splitlines(keepends=True):
            self._line += part
            ready += self._take(ended=part.endswith("\n"))
        return _clean(ready)

    def flush(self) -> list[str]:
        """Nothing more is written."""
        return _clean(self._take(ended=True) + self._sentences.flush())

    def _take(self, *, ended: bool) -> list[str]:
        said = _aloud(self._line, ended=ended)
        new, self._given = said[self._given :], len(said)
        if ended:
            self._line, self._given = "", 0
        return self._sentences.feed(f"{new}\n" if ended and said else new)


def _aloud(line: str, *, ended: bool) -> str:
    """Of one line, what surely is to be heard."""
    line = line.rstrip("\n")
    if _SILENT.match(line) or not (ended or _BEGUN.match(line)):
        return ""
    said = _BEHIND.sub("", _SAY.sub("", line, count=1))
    return said if ended else _HALF.sub("", said)


def _clean(sentences: list[str]) -> list[str]:
    whole = (" ".join(one.split()).strip(_EDGES) for one in sentences)
    return list(filter(None, whole))
