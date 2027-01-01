"""Her answer in two parts: what she holds in mind and what she wants to say.

The thought comes first, so the point comes out of it. Only what stands under SAY is for
the chat, and her voice finds the words for it (`broca/speech.py`). The shape may break
in a long talk, and then the rule is the same: a line of the thought never goes out,
wherever it stands, and a text with no thought in it is all for the chat.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ...core.code_fences import FENCED_CODE, map_outside_fences
from ...core.side_lines import value

_FENCE = "```"
_LENGTH = 300
_POINT = "point"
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
    "SAY": _POINT,
    "ГОВОРЮ": _POINT,
}
_ANY = "|".join(_WORDS)
_GLUES = len(set(_WORDS.values())) - 1
# The word may be bold or stand in a list.
_LABEL = (
    r"^[ \t]*(?:[-•>#]+[ \t]*|\d+[.)][ \t]*)?(?P<mark>\*\*|__|`)?"
    rf"(?P<word>{_ANY})(?(mark)(?:(?P=mark)[ \t]*:|:[ \t]*(?P=mark))|[ \t]*:)[ \t]*"
)
_STRICT = re.compile(_LABEL, re.MULTILINE)
_LINE = re.compile(rf"{_LABEL}(?P<rest>.*)$", re.MULTILINE)
# "Left: …" in the middle of a talk is talk; at the very beginning it is the shape.
_LOOSE = re.compile(_LABEL, re.MULTILINE | re.IGNORECASE)
# Several on one line: each gets its own. The number of a list stays with its word.
_GLUED = re.compile(
    rf"(?<=\S)(?<!^\d[.)])(?<!^[-•>#])[ \t(]+(?=(?:\*\*|__|`)?(?:{_ANY})(?:\*\*|__|`)?[ \t]*:)",
    re.MULTILINE,
)
_WORD = re.compile(rf"\b({_ANY})(?:\*\*|__|`)?[ \t]*:")


@dataclass(frozen=True, slots=True)
class Thought:
    """None: that line was not written; empty: there is nothing."""

    doing: str | None = None
    # Of what she does, the part she goes on with right after her words.
    left: str = ""
    ahead: str | None = None
    # Its moment, if it has one.
    when: str = ""
    waiting: str | None = None
    # What she wants to say; empty when nothing.
    point: str = ""

    @property
    def bare(self) -> bool:
        """No line of the thought in it."""
        return self.doing is None and self.ahead is None and self.waiting is None

    def written(self, point: str) -> str:
        """The whole answer for her history, in the shape she is asked to keep."""
        left = f". LEFT: {self.left}" if self.left else ""
        when = f". WHEN: {self.when}" if self.when else ""
        return (
            f"DOING: {self.doing or 'nothing'}{left}\n"
            f"MEAN TO: {self.ahead or 'nothing'}{when}\n"
            f"WAITING FOR: {self.waiting or 'nothing'}\n"
            f"SAY:\n{point}"
        )


def read(raw: str) -> Thought:
    text, label = _opened(raw.strip())
    marks = [mark for mark in label.finditer(text) if not _in_code(text, mark)]
    if not marks:
        return Thought(point=text)
    said = next((mark for mark in marks if _kind(mark) == _POINT), None)
    if said is not None:
        held = [mark for mark in marks if mark.start() < said.start()]
        return Thought(
            **_held(text[: said.start()], held), point=_point(text[said.end() :])
        )
    # No SAY: the thought ends with its last line, what comes after is the point.
    held = _once(marks)
    end = text.find("\n", held[-1].end())
    end = len(text) if end < 0 else end
    return Thought(**_held(text[:end], held), point=_point(text[end:]))


def _opened(text: str) -> tuple[str, re.Pattern[str]]:
    """The text, each word on its own line, and how to look for the words in it."""
    bare = re.sub(r"^```\w*\s*\n", "", text)
    if _LOOSE.match(bare):
        return _GLUED.sub("\n", bare, count=_GLUES), _LOOSE
    # Something stands before the thought. One such word alone may be talk.
    found = set(_WORD.findall(FENCED_CODE.sub("", text)))
    glues = _GLUES + 1 if len(found) > 1 else 0
    return (_GLUED.sub("\n", text, count=glues) if glues else text), _STRICT


def _in_code(text: str, mark: re.Match[str]) -> bool:
    return any(
        code.start() < mark.start() < code.end() for code in FENCED_CODE.finditer(text)
    )


def _kind(mark: re.Match[str]) -> str:
    return _WORDS[mark["word"].upper()]


def _once(marks: list[re.Match[str]]) -> list[re.Match[str]]:
    """Up to the first word that comes again: from there it is another thought."""
    kinds = [_kind(mark) for mark in marks]
    fresh = [kind not in kinds[:index] for index, kind in enumerate(kinds)]
    return marks[: fresh.index(False)] if False in fresh else marks


def _held(text: str, marks: list[re.Match[str]]) -> dict[str, str]:
    """A value goes on till the next word. Empty when she began with SAY."""
    ends = [mark.start() for mark in marks[1:]] + [len(text)]
    return {
        _kind(mark): value(text[mark.end() : end], _LENGTH)
        for mark, end in zip(marks, ends, strict=False)
    }


def _point(text: str) -> str:
    """Without what she wrote of the thought once more in the middle of it."""
    plain = map_outside_fences(_even_fences(text.strip()), _without_thought).strip()
    return "" if plain.strip(" .`<>").casefold() == "nothing" else plain


def _even_fences(text: str) -> str:
    """The whole answer stood in a code block: its other end is still here."""
    if text.count(_FENCE) % 2 == 0:
        return text
    if text.startswith(_FENCE):
        return text.removeprefix(_FENCE).strip()
    return text.removesuffix(_FENCE).strip()


def _without_thought(text: str) -> str:
    return _LINE.sub(_only_point, text)


def _only_point(line: re.Match[str]) -> str:
    return line["rest"] if _kind(line) == _POINT else ""
