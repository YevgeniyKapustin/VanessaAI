"""What she is saying aloud now, and what she had no time to say.

Whoever is cut short knows where they broke off and what they still meant to say.
"""

from __future__ import annotations

from .bearings import ago

# It is on her tongue so long.
_KEPT = 120.0
_MUTE = "Your voice does not sound now: your words only stand above your head."


class Aloud:
    def __init__(self) -> None:
        self.forget()

    def forget(self) -> None:
        self._now = self._said = self._left = ""
        self._at = 0.0
        # Her last words made no sound.
        self.mute = False

    def says(self, words: str) -> None:
        """These words begin to sound, behind those before them."""
        self._now, self._left = f"{self._now} {words}".strip(), ""

    def over(self, said: str, left: str, now: float) -> None:
        """``left``: what nobody has heard, because she was cut short."""
        self._now, self._said, self._left, self._at = "", said, left, now

    def told(self, now: float) -> str:
        mute = _MUTE if self.mute else ""
        return "\n".join(filter(None, (mute, self._words(now))))

    def _words(self, now: float) -> str:
        if self._now:
            return f"You are saying aloud just now: «{self._now}»"
        if not self._left or now - self._at > _KEPT:
            return ""
        said = f"after «{self._said}»" if self._said else "before the first word"
        return f"You broke off {ago(now - self._at)} {said}. Unsaid: «{self._left}»"
