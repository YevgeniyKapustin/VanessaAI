"""Where she is among the others: who is beside her, how near, and what her legs do.

A person knows it all the time and without a thought. Her eyes measure it where her
body is, and it is before her in any talk there.
"""

from __future__ import annotations

_PERSON = {
    "near": "{name} is right before you.",
    "off": "{name} is some steps away from you.",
    "unseen": "{name} is somewhere near, out of your sight.",
}
_ALONE = "Nobody is beside you."
_WALKS = "You walk after them."


class Space:
    def __init__(self) -> None:
        self._person = ""
        self._walks = False

    @property
    def beside(self) -> bool:
        """Somebody is with her."""
        return bool(self._person)

    def take(self, person: str, *, walks: bool) -> bool:
        """What her body tells. True when it is another place than before."""
        changed = person != self._person
        self._person, self._walks = person, walks
        return changed and self.beside

    def told(self, name: str) -> str:
        where = _PERSON.get(self._person, _ALONE).format(name=name)
        return f"{where} {_WALKS}" if self._walks else where
