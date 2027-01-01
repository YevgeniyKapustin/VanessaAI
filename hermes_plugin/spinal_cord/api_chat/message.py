"""One message of an app as the rest of her reads it."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ...config.settings import settings
from ..inbound import Inbound
from .ids import Ids

_UNNAMED = "your owner"
_NO_WORDS = "[attachment]"


def read(ids: Ids, session: str, content: Any) -> Inbound:
    author = _author()
    name = str(author.get("name") or author.get("id") or "")
    # A chat of several people opens each message with the name of its author.
    text = _text(content).removeprefix(f"[{name}] ").strip()
    return Inbound(
        chat_id=ids.chat(session),
        private=True,
        sender_id=ids.person(str(author.get("id") or name)) if name else _owner(ids),
        sender_name=name or next(iter(settings.owner_names), _UNNAMED),
        text=text or _NO_WORDS,
        sent_at=datetime.now(UTC),
    )


def _owner(ids: Ids) -> int:
    """The key of the API is the owner's, and so is a message with no author."""
    return min(settings.owner_ids, default=0) or ids.person(_UNNAMED)


def _author() -> dict[str, Any]:
    """Whom the app names as the author, when it does."""
    try:
        from gateway.session_ingress import admission_author
    except ImportError:
        return {}
    return admission_author.get() or {}


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    parts = content if isinstance(content, list) else []
    texts = [part.get("text") for part in parts if isinstance(part, dict)]
    return "\n".join(text for text in texts if isinstance(text, str))
