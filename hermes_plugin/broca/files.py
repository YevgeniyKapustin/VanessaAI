"""Files in an answer.

Hermes uploads every file an answer names: a ``MEDIA:`` line or a bare path. A
guest can talk the model into naming any path of the host, so from an answer to
a guest only pictures of the chat itself get through.
"""

from __future__ import annotations

import re
from pathlib import Path

from hermes_constants import get_hermes_home

_TAG = re.compile(r"""(?m)^[ \t]*[`"'*_]{0,3}MEDIA:[ \t]*(?P<path>[^\n]+?)[ \t]*$""")
_TAG_WORD = re.compile(r"MEDIA:|\[\[(?:audio_as_voice|as_document)\]\]", re.IGNORECASE)
# The folder part of an absolute path; what stays is the bare file name.
_FOLDER = re.compile(
    r"(?<![/:\w.])(?:~[/\\]|/|[A-Za-z]:[/\\])"
    r"(?:(?:[^\s/\\:]+[/\\])+|(?=[\w.-]+\.\w))"
)
_PICTURES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})
_CACHES = ("cache", "image_cache")


def has_file(text: str) -> bool:
    return "MEDIA:" in text


def without_paths(text: str) -> str:
    """For the chat log: paths of the host are nobody's business."""
    return _TAG.sub("[file]", text)


def _is_chat_picture(raw: str) -> bool:
    path = Path(raw.strip("`\"'*_ "))
    if path.suffix.lower() not in _PICTURES:
        return False
    resolved = path.resolve()
    home = Path(get_hermes_home()).resolve()
    return any(resolved.is_relative_to(home / cache) for cache in _CACHES)


def for_guest(text: str) -> str:
    pictures = [m["path"] for m in _TAG.finditer(text) if _is_chat_picture(m["path"])]
    body = _FOLDER.sub("", _TAG_WORD.sub("", _TAG.sub("", text))).strip()
    return "\n".join([body, *(f"MEDIA:{path}" for path in pictures)]).strip()
