"""Tells her owner that her model does not answer, or that no voice comes.

A failed quick look lets the message pass, so without a word an outage looks
like her own choice to keep quiet.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

_NO_MONEY = 402
# One timeout is not an outage yet.
_IN_A_ROW = 3


@dataclass(frozen=True, slots=True)
class Words:
    """Fixed ones: there is no model to write them."""

    no_money: str
    down: str


MODEL = Words(
    "У модели кончились деньги на счёте, она не отвечает. "
    "Пока не пополнить, в группах молчу.",
    "Модель не отвечает ({error}). Пока так, в группах молчу.",
)
VOICE = Words(
    "У сервиса голоса кончились кредиты, голос не звучит. "
    "Пока не пополнить, в VRChat мои слова только над головой.",
    "Голос не звучит ({error}). Пока так, в VRChat мои слова только над головой.",
)

# Chat and text; None when the message did not go.
Post = Callable[[int, str], Awaitable[int | None]]


class Alarm:
    """One message per outage; an answer of the model ends the outage."""

    def __init__(self, post: Post, owner: int, words: Words = MODEL) -> None:
        self._post = post
        self._words = words
        self._owner = owner
        self._failures = 0
        self._told = False

    def worked(self) -> None:
        self._failures = 0
        self._told = False

    async def failed(self, error: Exception) -> None:
        self._failures += 1
        no_money = _is_money(error)
        if not self._owner or self._told:
            return
        if not no_money and self._failures < _IN_A_ROW:
            return
        down = self._words.down.format(error=type(error).__name__)
        # Set before the sending: several messages may fail at the same time.
        self._told = True
        text = self._words.no_money if no_money else down
        self._told = await self._post(self._owner, text) is not None


def _is_money(error: Exception) -> bool:
    """A service of voices tells it only in words."""
    spent = getattr(error, "status_code", None) == _NO_MONEY
    return spent or "exceeds your quota" in str(error)
