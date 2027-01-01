"""Split the model's answer into chat blocks and side markers."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from .files import has_file

logger = logging.getLogger(__name__)

# What is left of a longer answer goes as one message.
MAX_BLOCKS = 10
MAX_CHIPS = 3
SILENT = "[SILENT]"

_NEXT = re.compile(r"\[next\]", re.IGNORECASE)
# A new paragraph is a new message too, as a person writes in a chat.
_BREAK = re.compile(r"\[next\]|\n[ \t]*\n", re.IGNORECASE)
# The model sometimes translates the marker: any short bracket alone on a line.
_LOST_NEXT = re.compile(r"(?m)^[ \t]*\[[^\[\]\n]{1,60}\][ \t]*$")
_REACTION = re.compile(r"\[reaction:\s*([^\]\s]+)\s*\]", re.IGNORECASE)
_STICKER = re.compile(r"\[sticker:\s*([\w-]+)\s*\]", re.IGNORECASE)
# A follow-up she offers as a button under the answer.
_CHIP = re.compile(r"\[chip:\s*([^\[\]\n]{1,60}?)\s*\]", re.IGNORECASE)
_PHOTO = re.compile(r"\[photo:\s*(\d{1,9})\s*\]", re.IGNORECASE)
_SILENCE = re.compile(r"^\s*\[(?:silent|ignore)\]", re.IGNORECASE)
_ANSWER = re.compile(r"^\s*\[answer\]\s*", re.IGNORECASE)
# A tool call the model wrote as text (DeepSeek's own markup and the common
# tags), up to the end of the answer. Hermes did not run it.
_RAW_CALL = re.compile(
    r"<[|\uff5c\s]*DSML.*|^[ \t]*<(?:tool_calls?|function_calls|invoke)\b.*",
    re.IGNORECASE | re.DOTALL | re.MULTILINE,
)
_BROKEN = "Something broke halfway, write again."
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
    chips: tuple[str, ...] = ()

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
    parts = [part.strip() for part in _BREAK.split(marked) if part.strip()]
    if len(parts) > MAX_BLOCKS:
        parts = [*parts[: MAX_BLOCKS - 1], "\n\n".join(parts[MAX_BLOCKS - 1 :])]
    return tuple(parts)


def _without_raw_call(text: str) -> str:
    """Nobody should read the markup or think that the thing was done."""
    if "```" in text or not _RAW_CALL.search(text):
        return text
    logger.warning("the model wrote a tool call as text, it did not run")
    return f"{_RAW_CALL.sub('', text).strip()}\n[next]\n{_BROKEN}"


def parse(raw: str) -> Reply:
    """Empty ``Reply`` means silence."""
    if _SILENCE.match(raw):
        return Reply()
    body = _without_raw_call(_ANSWER.sub("", raw))
    reaction = _allowed_reaction(_first(_REACTION, body))
    sticker, photo = _first(_STICKER, body), _first(_PHOTO, body)
    chips = tuple(dict.fromkeys(_CHIP.findall(body)))[:MAX_CHIPS]
    for marker in (_REACTION, _STICKER, _PHOTO, _CHIP):
        body = marker.sub("", body)
    blocks = _blocks(body) if body.strip() else ()
    number = int(photo) if photo else None
    return Reply(blocks, reaction, sticker, number, chips)
