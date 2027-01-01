"""How awake she is and in what mood: the gain of the whole cortex.

In a person the brainstem holds the systems that set it (noradrenaline, serotonin,
dopamine). It decides nothing for her: it changes what reaches her and what comes
to her mind. The regions get it as a value; `cortex/inside.py` makes it.
"""

from __future__ import annotations

from dataclasses import dataclass

# What is of the colour of her mood comes easier by up to this part.
_TINT = 0.5


@dataclass(frozen=True, slots=True)
class Tone:
    # 0: can hardly keep her eyes open, 1: rested.
    alertness: float = 1.0
    # -1: very low, 1: very good.
    mood: float = 0.0

    def room(self, most: int, least: int) -> int:
        """How many things fit now."""
        return round(least + (most - least) * min(1.0, max(0.0, self.alertness)))

    def tinted(self, sign: int) -> float:
        """How much more a pleasant (1) or unpleasant (-1) thing weighs now."""
        return max(0.5, 1 + _TINT * self.mood * sign)


RESTED = Tone()
