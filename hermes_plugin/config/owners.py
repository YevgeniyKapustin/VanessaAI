"""Owner Telegram accounts."""

from __future__ import annotations

from .settings import settings


def is_owner(telegram_id: int | None) -> bool:
    return bool(telegram_id) and telegram_id in settings.owner_ids
