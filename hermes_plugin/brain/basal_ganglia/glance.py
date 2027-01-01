"""What her quick look came to, read from the answer of the model."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ...spinal_cord.body import Place

# The model puts any sign after the word, and a decision not recognised here
# would go to the chat as her line.
_DECISION = re.compile(
    r"\W*(PASS|REACT|SPEAK|SAY)\b[\s.,:;!*—–-]*(.*)", re.IGNORECASE | re.DOTALL
)
# In a live talk each has a line of its own, and "do" may begin what she says.
_LIVE = re.compile(r"\W*(PASS|SPEAK|SAY|MORE|DO)\b[\s.,:;!*—–-]*(.*)")


@dataclass(frozen=True, slots=True)
class Glance:
    speak: bool
    reason: str
    reaction: str | None = None
    # A short line she writes at once, before her turn or in place of it.
    line: str | None = None
    # What her body does at once.
    moves: tuple[str, ...] = ()


PASS = Glance(speak=False, reason="look_pass")
# Not her choice: the model did not answer.
FAILED = Glance(speak=False, reason="look_failed")


def written(answer: str, place: Place, *, busy: bool = False) -> Glance:
    """Where people write: the answer itself comes later, out of her turn."""
    answer = answer.replace("`", "").strip()
    found = _DECISION.match(answer)
    word, rest = (found[1].upper(), found[2]) if found else ("", answer)
    if word == "SAY" and not busy:
        line = _line(rest.splitlines())
        return Glance(speak=True, reason="look_said", line=line) if line else PASS
    if word == "SAY" or (answer and not word):
        # She wrote the reply itself instead of a decision: she wants to speak.
        return Glance(speak=True, reason="look_wrote")
    return _decided(word, rest, place)


def spoken(answer: str) -> Glance:
    """In a live talk: what she says at once is her answer, unless there is MORE."""
    said: dict[str, list[str]] = {}
    for line in answer.replace("`", "").splitlines():
        found = _LIVE.match(line)
        word, rest = (found[1], found[2]) if found else ("SAY", line)
        said.setdefault(word, []).append(rest)
    line, more = _line(said.get("SAY", [])), "MORE" in said or "SPEAK" in said
    moves = tuple(filter(None, map(str.strip, said.get("DO", []))))
    if not (line or more or moves):
        return PASS
    reason = "look_said" if more else "look_answered"
    return Glance(speak=more, reason=reason, line=line or None, moves=moves)


def _decided(word: str, rest: str, place: Place) -> Glance:
    if word == "SPEAK":
        return Glance(speak=True, reason="look_speak")
    if word == "REACT":
        return _reaction(rest.split(), place)
    return PASS


def _reaction(words: list[str], place: Place) -> Glance:
    emoji = words[0].replace("\ufe0f", "") if words else ""
    if emoji in place.reactions:
        return Glance(speak=False, reason="look_react", reaction=emoji)
    return PASS


def _line(lines: list[str]) -> str:
    """Extra spaces go, her line breaks stay."""
    parts = [" ".join(part.split()) for part in lines]
    return "\n".join(filter(None, parts)).strip(' "«»—-')
