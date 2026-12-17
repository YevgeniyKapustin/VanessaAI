"""Split the model's answer into chat blocks and side markers."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .files import has_file

MAX_BLOCKS = 5
SILENT = "[SILENT]"

_NEXT = re.compile(r"\[next\]", re.IGNORECASE)
# The model sometimes translates the marker: any short bracket alone on a line.
_LOST_NEXT = re.compile(r"(?m)^[ \t]*\[[^\[\]\n]{1,60}\][ \t]*$")
_REACTION = re.compile(r"\[reaction:\s*([^\]\s]+)\s*\]", re.IGNORECASE)
_STICKER = re.compile(r"\[sticker:\s*([\w-]+)\s*\]", re.IGNORECASE)
_PHOTO = re.compile(r"\[photo:\s*(\d{1,9})\s*\]", re.IGNORECASE)
_SILENCE = re.compile(r"^\s*\[(?:silent|ignore)\]", re.IGNORECASE)
_ANSWER = re.compile(r"^\s*\[answer\]\s*", re.IGNORECASE)
_VARIATION = "\ufe0f"
REACTIONS = frozenset(
    [
        "👍",
        "👎",
        "❤",
        "🔥",
        "🥰",
        "👏",
        "😁",
        "🤔",
        "🤯",
        "😱",
        "🤬",
        "😢",
        "🎉",
        "🤩",
        "🤮",
        "💩",
        "🙏",
        "👌",
        "🤡",
        "🥱",
        "😍",
        "💯",
        "🤣",
        "⚡",
        "🏆",
        "💔",
        "🤨",
        "😐",
        "😭",
        "🤓",
        "👻",
        "👀",
        "🎃",
        "🙈",
        "😇",
        "😨",
        "🤝",
        "🤗",
        "🫡",
        "🥹",
        "🤪",
        "😎",
    ]
)


@dataclass(frozen=True, slots=True)
class Reply:
    blocks: tuple[str, ...] = ()
    reaction: str | None = None
    sticker: str | None = None
    photo: int | None = None

    @property
    def text(self) -> str:
        return "\n\n".join(self.blocks)


def _allowed_reaction(raw: str | None) -> str | None:
    emoji = (raw or "").replace(_VARIATION, "")
    return emoji if emoji in REACTIONS else None


def _first(pattern: re.Pattern[str], text: str) -> str | None:
    match = pattern.search(text)
    return match.group(1) if match else None


def _blocks(text: str) -> tuple[str, ...]:
    if "```" in text or has_file(text):
        # A marker inside a code block is code, and Hermes itself must send the
        # message that names a file: keep such an answer whole.
        return (_NEXT.sub("", text).strip(),)
    marked = _LOST_NEXT.sub("[next]", text)
    parts = [part.strip() for part in _NEXT.split(marked) if part.strip()]
    if len(parts) > MAX_BLOCKS:
        parts = [*parts[: MAX_BLOCKS - 1], "\n\n".join(parts[MAX_BLOCKS - 1 :])]
    return tuple(parts)


def parse(raw: str) -> Reply:
    """Empty ``Reply`` means silence."""
    if _SILENCE.match(raw):
        return Reply()
    body = _ANSWER.sub("", raw)
    reaction = _allowed_reaction(_first(_REACTION, body))
    sticker, photo = _first(_STICKER, body), _first(_PHOTO, body)
    for marker in (_REACTION, _STICKER, _PHOTO):
        body = marker.sub("", body)
    blocks = _blocks(body) if body.strip() else ()
    return Reply(blocks, reaction, sticker, int(photo) if photo else None)
