"""Tells her owner that her model does not answer.

A failed quick look lets the message pass, so without a word an outage looks
like her own choice to keep quiet.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

_NO_MONEY = 402
# One timeout is not an outage yet.
_IN_A_ROW = 3
# Fixed words: there is no model to write them.
_NO_MONEY_TEXT = (
    "У модели кончились деньги на счёте, она не отвечает. "
    "Пока не пополнить, в группах молчу."
)
_DOWN_TEXT = "Модель не отвечает ({error}). Пока так, в группах молчу."

# Chat and text; None when the message did not go.
Post = Callable[[int, str], Awaitable[int | None]]


class Alarm:
    """One message per outage; an answer of the model ends the outage."""

    def __init__(self, post: Post, owner: int) -> None:
        self._post = post
        self._owner = owner
        self._failures = 0
        self._told = False

    def worked(self) -> None:
        self._failures = 0
        self._told = False

    async def failed(self, error: Exception) -> None:
        self._failures += 1
        no_money = getattr(error, "status_code", None) == _NO_MONEY
        if not self._owner or self._told:
            return
        if not no_money and self._failures < _IN_A_ROW:
            return
        text = _DOWN_TEXT.format(error=type(error).__name__)
        # Set before the sending: several messages may fail at the same time.
        self._told = True
        sent = await self._post(self._owner, _NO_MONEY_TEXT if no_money else text)
        self._told = sent is not None
