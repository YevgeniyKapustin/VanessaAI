"""When she sleeps and how awake she is: the two-process model of Borbély.

A pressure of sleep rises while she is awake and falls while she sleeps, and her
inner clock moves the two thresholds through the day. It is all computed from the
time passed, so a restart or a machine that was off breaks nothing.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import astuple, dataclass, replace
from datetime import datetime, timedelta, tzinfo

from ...db import Database
from ..hippocampus import trace_store
from .entrain import USUAL_PEAK, moved

# Time constants of the pressure awake and asleep, in seconds, as measured in people.
_RISE, _FALL = 18.2 * 3600, 4.2 * 3600
# The pressure at which a person gets sleepy and at which they wake.
_SLEEPY, _RESTED = 0.67, 0.17
# How far the inner clock moves both through the day.
_SWING = 0.1
# Just woken she is not fully there yet: sleep inertia.
_INERTIA = 1800
_STEP = 300
# With no beat this long nobody saw her: she fell asleep by herself when sleepy.
_UNWATCHED = 3600
# No day and no night of hers is longer.
_FAR = 48 * 3600
# After her last word at night she is up for so long.
_UP = 900
# A live feeling of level 5 moves sleepiness this far; under level 3 none does.
_KEEPS_UP, _FULL, _STRONG = 0.06, 5, 3

# ``awake_for`` seconds: how much faster today's load makes the pressure rise.
Load = Callable[[float], float]


@dataclass(slots=True)
class State:
    at: float
    pressure: float
    # Since when she sleeps; 0: she is awake.
    asleep: float = 0.0
    woke: float = 0.0
    # The local hour when her clock keeps her awake the most.
    peak: float = USUAL_PEAK
    peak_at: float = 0.0


class Rhythm:
    def __init__(self, db: Database, zone: tzinfo, load: Load) -> None:
        self._db = db
        self._zone = zone
        self._load = load

    def kept(self) -> bool:
        """False on a new install, before her first beat."""
        return bool(self._db.rows("SELECT 1 FROM rhythm"))

    def state(self, now: float) -> State:
        """As it is by now; nothing is written."""
        rows = self._db.rows(
            "SELECT at, pressure, asleep, woke, peak, peak_at FROM rhythm"
        )
        state = State(*rows[0]) if rows else self._first(now)
        return self._advance(state, now)

    def beat(self, now: float) -> State:
        state = self.state(now)
        self._keep(state)
        return state

    def fall_asleep(self, now: float) -> State:
        state = self.state(now)
        self._sleep(state)
        self._keep(state)
        return state

    def sleepy(self, state: State) -> bool:
        over = state.pressure - _SLEEPY - self._clock(state)
        return over > 0 and over > self._kept_up(state.at)

    def up(self, state: State, now: float) -> bool:
        """Woken in her sleep and not yet back to it: she has just said something."""
        since = max(state.asleep, now - _UP)
        return bool(state.asleep and self._words(since, now))

    def threshold(self, state: State) -> float:
        """The pressure at which she gets sleepy or, asleep, wakes up."""
        return (_RESTED if state.asleep else _SLEEPY) + self._clock(state)

    def turns(self, now: float) -> float:
        """When she falls asleep or wakes next, if nobody and nothing keeps her up."""
        state = self.state(now)
        asleep, last = bool(state.asleep), now + _FAR
        while state.at < last and bool(state.asleep) == asleep:
            if not asleep and self.sleepy(state):
                break
            self._pass(state, _STEP, 1.0, ())
        return state.at

    def alertness(self, state: State, now: float) -> float:
        """From 0, can hardly keep her eyes open, to 1, rested."""
        value = (_SLEEPY + self._clock(state) - state.pressure) / (_SLEEPY - _RESTED)
        # The clock holds a person up all evening and lets go just before sleep.
        value = math.sqrt(min(1.0, max(0.0, value)))
        return value / 2 if self.just_woke(state, now) else value

    def just_woke(self, state: State, now: float) -> bool:
        return now - state.woke < _INERTIA

    def _first(self, now: float) -> State:
        """As if she had woken rested yesterday morning and lived on by herself."""
        local = datetime.fromtimestamp(now, self._zone) - timedelta(days=1)
        woke = local.replace(hour=8, minute=0, second=0, microsecond=0).timestamp()
        state = State(at=woke, pressure=0.0, woke=woke)
        state.pressure = _RESTED + self._clock(state)
        return state

    def _advance(self, state: State, now: float) -> State:
        # A clock set back takes nothing from her.
        state = replace(state, at=min(state.at, now), woke=min(state.woke, now))
        state.asleep = min(state.asleep, now)
        unwatched = now - state.at > _UNWATCHED
        load = 1.0 if unwatched else self._load(now - state.woke)
        woken = state.asleep or unwatched
        words = self._words(state.at - _UP, now) if woken else ()
        while state.at < now:
            self._pass(state, min(_STEP, now - state.at), load, words)
            if unwatched and not state.asleep and self.sleepy(state):
                self._sleep(state)
        return state

    def _pass(
        self, state: State, seconds: float, load: float, words: Sequence[float]
    ) -> None:
        """``words``: when she spoke. Asleep, that time counts as one awake."""
        state.at += seconds
        since = max(state.asleep, state.at - _UP)
        if not state.asleep or any(since < word <= state.at for word in words):
            rest = (1 - state.pressure) * math.exp(-seconds * load / _RISE)
            state.pressure = 1 - rest
            return
        state.pressure *= math.exp(-seconds / _FALL)
        if state.pressure < _RESTED + self._clock(state):
            state.asleep, state.woke = 0.0, state.at

    def _words(self, since: float, until: float) -> list[float]:
        rows = self._db.rows(
            "SELECT created_at FROM messages WHERE role = 'assistant' "
            "AND created_at > ? AND created_at <= ?",
            since,
            until,
        )
        return [at for (at,) in rows]

    def _kept_up(self, now: float) -> float:
        """A strong feeling keeps a person up."""
        live = trace_store.alive(self._db, now)
        most = max((one.level(now) for one in live if one.at <= now), default=0.0)
        return _KEEPS_UP * most / _FULL if most >= _STRONG else 0.0

    def _sleep(self, state: State) -> None:
        """Once a sleep the people around her set her clock."""
        state.asleep = state.at
        state.peak = moved(self._db, self._zone, state.peak, state.at - state.peak_at)
        state.peak_at = state.at

    def _clock(self, state: State) -> float:
        local = datetime.fromtimestamp(state.at, self._zone)
        hour = local.hour + local.minute / 60
        return _SWING * math.cos(math.tau * (hour - state.peak) / 24)

    def _keep(self, state: State) -> None:
        self._db.write(
            "INSERT OR REPLACE INTO rhythm VALUES (1, ?, ?, ?, ?, ?, ?)",
            *astuple(state),
        )
