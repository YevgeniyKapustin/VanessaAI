"""The buttons of her follow-ups."""

from __future__ import annotations

from typing import Any

PREFIX = "vchip:"
# The button of a follow-up somebody already asked: it only shows which one.
ASKED = f"{PREFIX}-"


def keyboard(labels: tuple[str, ...] | list[str], *, asked: bool = False) -> Any:
    """One follow-up per row; the label is read back from the pressed button."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    rows = [
        [InlineKeyboardButton(label, callback_data=ASKED if asked else f"{PREFIX}{i}")]
        for i, label in enumerate(labels)
    ]
    return InlineKeyboardMarkup(rows)
