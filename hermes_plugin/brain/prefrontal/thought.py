"""Her answer in two parts: what she holds in mind and what she wants to say.

The thought comes first, so the point comes out of it. Only what stands under SAY is for
the chat, and her voice finds the words for it (`broca/speech.py`). The shape may break
in a long talk, and then the rule is the same: a line of the thought never goes out,
wherever it stands, and a text with no thought in it is all for the chat.
"""

from __future__ import annotations

import re

from ...core.code_fences import map_outside_fences
from .thought_shape import Line, Thought
from .thought_values import Part, items, numbers, plain
from .thought_words import LINE, POINT, kind, number, once, opened

__all__ = ["Line", "Thought", "read", "told"]

_FENCE = "```"
# «Nothing, the ring is done»: nothing to go on with, and what came of it.
_NO = re.compile(r"^[\s`*]*(?:nothing|none|ничего|нет)\b[\s`*.,;:—–-]*", re.IGNORECASE)


def read(raw: str) -> Thought:
    text, marks = opened(raw.strip())
    if not marks:
        return Thought(point=text)
    # "Done: here is the link" is talk.
    if {kind(mark) for mark in marks} == {"done"}:
        return Thought(point=raw.strip())
    said = next((mark for mark in marks if kind(mark) == POINT), None)
    if said is not None:
        held = [mark for mark in marks if mark.start() < said.start()]
        return _thought(text[: said.start()], held, text[said.end() :])
    # No SAY: the thought ends with its last line, what comes after is the point.
    held = once(text, marks)
    end = text.find("\n", held[-1].end())
    end = len(text) if end < 0 else end
    return _thought(text[:end], held, text[end:])


def told(raw: str) -> str:
    """What she says came of a turn of her own: the words before her thought.

    Without them it stands where the model likes to tell it, under DOING or DONE.
    """
    text, marks = opened(raw.strip())
    if not marks:
        return text
    if before := text[: marks[0].start()].strip():
        return before
    held = _parts(text, marks)
    words = [
        _NO.sub("", part.text).strip()
        for part in held
        if part.kind in ("doing", "done")
    ]
    return next((one for one in words if re.search(r"[^\W\d]", one)), "")


def _thought(text: str, marks: list[re.Match[str]], said: str) -> Thought:
    """A value goes on till the next word. Empty when she began with SAY."""
    parts = _parts(text, marks)
    last = {part.kind: part.text for part in parts}
    return Thought(
        doing=plain(last["doing"]) if "doing" in last else None,
        left=plain(last.get("left", "")),
        ahead=items(parts, "ahead"),
        waiting=items(parts, "waiting"),
        done=numbers(last.get("done", "")),
        point=_point(said),
        labelled=bool(parts),
    )


def _parts(text: str, marks: list[re.Match[str]]) -> list[Part]:
    ends = [mark.start() for mark in marks[1:]] + [len(text)]
    return [
        Part(kind(mark), number(mark), text[mark.end() : end])
        for mark, end in zip(marks, ends, strict=False)
    ]


def _point(text: str) -> str:
    """Without what she wrote of the thought once more in the middle of it."""
    clean = map_outside_fences(_even_fences(text.strip()), _without_thought).strip()
    return "" if clean.strip(" .`<>").casefold() == "nothing" else clean


def _even_fences(text: str) -> str:
    """The whole answer stood in a code block: its other end is still here."""
    if text.count(_FENCE) % 2 == 0:
        return text
    if text.startswith(_FENCE):
        return text.removeprefix(_FENCE).strip()
    return text.removesuffix(_FENCE).strip()


def _without_thought(text: str) -> str:
    return LINE.sub(_only_point, text)


def _only_point(line: re.Match[str]) -> str:
    return line["rest"] if kind(line) == POINT else ""
