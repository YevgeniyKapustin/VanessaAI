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
# What her hands give, not her voice: the words go without it and it goes as it is.
_HANDED = re.compile(
    rf"{_TAG.pattern}|MEDIA:[ \t]*\S+|(?i:\[photo:\s*\d{{1,9}}\s*\]"
    r"|\[\[(?:audio_as_voice|as_document)\]\])"
)
_PICTURES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})
_CACHES = ("cache", "image_cache")


def has_file(text: str) -> bool:
    return "MEDIA:" in text


def without_paths(text: str) -> str:
    """For the chat log: paths of the host are nobody's business."""
    return _TAG.sub("[file]", text)


def handed(text: str) -> tuple[str, str]:
    """What is to be said, and what goes beside it: files, a picture of the chat."""
    beside = "\n".join(found[0].strip() for found in _HANDED.finditer(text))
    return (_HANDED.sub("[file]", text) if without_handed(text) else ""), beside


def without_handed(text: str) -> str:
    """Her voice gives no files, whatever it has read in the talk."""
    return _HANDED.sub("", text).replace("[file]", "").strip()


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
