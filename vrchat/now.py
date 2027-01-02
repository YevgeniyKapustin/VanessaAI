"""What goes on with her at this moment, as far as her body has to know."""

from __future__ import annotations

import time

# She has heard it and thinks, no longer than this.
THINKS = 8.0


class Now:
    def __init__(self) -> None:
        # Somebody speaks to her.
        self.listens = False
        # How awake she is, from 0, asleep, to 1. Her mind tells it.
        self.awake = 1.0
        self._thinks_till = self._speaks_till = self._heard_at = 0.0

    @property
    def thinks(self) -> bool:
        return time.monotonic() < self._thinks_till

    @property
    def speaks(self) -> bool:
        return time.monotonic() < self._speaks_till

    @property
    def left(self) -> float:
        """Seconds of her voice that have not sounded yet."""
        return max(0.0, self._speaks_till - time.monotonic())

    @property
    def since(self) -> float:
        """How long ago they have said the last thing."""
        return time.monotonic() - self._heard_at

    @property
    def asleep(self) -> bool:
        """A voice opens her eyes before her mind has woken."""
        return not (self.awake or self.listens or self.thinks or self.speaks)

    def heard(self) -> None:
        self.listens = False
        self._heard_at = time.monotonic()
        self._thinks_till = self._heard_at + THINKS

    def has_thought(self) -> None:
        self._thinks_till = 0.0

    def says(self, seconds: float) -> None:
        """So much more of her voice."""
        self.has_thought()
        self._speaks_till = max(time.monotonic(), self._speaks_till) + seconds

    def hushed(self) -> None:
        self._speaks_till = 0.0
