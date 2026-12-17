"""Owner Telegram accounts."""

from __future__ import annotations

from .settings import settings


def is_owner(telegram_id: int | None) -> bool:
    return bool(telegram_id) and telegram_id in settings.owner_ids


def owner_id_for(sender_telegram_id: int | None) -> int:
    """The sender's own id when the sender is an owner, else the first owner id."""
    if is_owner(sender_telegram_id):
        return int(sender_telegram_id or 0)
    return min(settings.owner_ids, default=0)
