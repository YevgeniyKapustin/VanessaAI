"""What her skin feels: a hand of another on her, where and for how long."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass

from .bearings import ago

# So long a touch stays with her after it is over.
_STAYS = 90.0
# The places are named by the avatar: nobody needs them longer.
_LONGEST = 24


@dataclass(slots=True)
class Hand:
    since: float
    strokes: bool
    # When it was taken away; None: it is still there.
    gone: float | None = None


class Skin:
    def __init__(self) -> None:
        self._hands: dict[str, Hand] = {}

    def take(self, places: Mapping[str, bool]) -> str:
        """Where a hand is now. What is news of it; empty: nothing that catches her."""
        now = time.time()
        for place, hand in self._hands.items():
            if hand.gone is None and place not in places:
                hand.gone = now
        news = {
            name: strokes
            for place, strokes in places.items()
            if self._is_news(name := place[:_LONGEST], now, strokes=strokes)
        }
        touched = [name for name, strokes in news.items() if not strokes]
        stroked = [name for name, strokes in news.items() if strokes]
        return " ".join((*_told("touches", touched), *_told("strokes", stroked)))

    def _is_news(self, place: str, now: float, *, strokes: bool) -> bool:
        hand = self._hands.get(place)
        if hand is None or hand.gone is not None:
            self._hands[place] = Hand(now, strokes)
            return True
        begins = strokes and not hand.strokes
        hand.strokes = strokes
        return begins

    def told(self, now: float) -> str:
        """Now and lately."""
        lines = []
        for place, hand in self._hands.items():
            if hand.gone is None:
                does = "is stroking" if hand.strokes else "has a hand on"
                lines.append(
                    f"{{hand}} {does} your {place}, {_long(now - hand.since)}."
                )
            elif now - hand.gone < _STAYS:
                did = "stroked" if hand.strokes else "touched"
                long = _long(hand.gone - hand.since)
                lines.append(
                    f"{ago(now - hand.gone)} {{hand}} {did} your {place}, {long}."
                )
        return " ".join(line[0].upper() + line[1:] for line in lines)


def _told(does: str, places: list[str]) -> list[str]:
    return [f"{{hand}} {does} your {' and your '.join(places)}."] if places else []


def _long(seconds: float) -> str:
    return f"for {max(1, round(seconds))} s"
