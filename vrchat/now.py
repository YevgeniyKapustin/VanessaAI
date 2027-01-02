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
        self._thinks_till = self._speaks_till = 0.0

    @property
    def thinks(self) -> bool:
        return time.monotonic() < self._thinks_till

    @property
    def speaks(self) -> bool:
        return time.monotonic() < self._speaks_till

    @property
    def asleep(self) -> bool:
        """A voice opens her eyes before her mind has woken."""
        return not (self.awake or self.listens or self.thinks or self.speaks)

    def heard(self) -> None:
        self.listens = False
        self._thinks_till = time.monotonic() + THINKS

    def has_thought(self) -> None:
        self._thinks_till = 0.0

    def says(self, seconds: float) -> None:
        """So much more of her voice."""
        self.has_thought()
        self._speaks_till = max(time.monotonic(), self._speaks_till) + seconds
