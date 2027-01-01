"""What she holds in mind and what she wants to say, as one answer of hers has it."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Line:
    """One thing she means to do or waits for."""

    what: str
    # Its moment, if it has one.
    when: str = ""
    # The number of an item she already has; 0: a new one.
    number: int = 0

    def written(self, word: str) -> str:
        front = f"#{self.number} " if self.number else ""
        when = f". WHEN: {self.when}" if self.when else ""
        return f"{front}{word}: {self.what}{when}"


@dataclass(frozen=True, slots=True)
class Thought:
    # None: the line was not written; empty: there is nothing.
    doing: str | None = None
    # Of what she does, the part she goes on with right after her words.
    left: str = ""
    ahead: tuple[Line, ...] = ()
    waiting: tuple[Line, ...] = ()
    # Numbers of what is done or no longer holds.
    done: tuple[int, ...] = ()
    # What she wants to say; empty when nothing.
    point: str = ""
    # A word of the thought stood in the text, if only before "nothing".
    labelled: bool = field(default=False, compare=False)

    @property
    def bare(self) -> bool:
        """No line of the thought in it."""
        held = (self.left, self.ahead, self.waiting, self.done, self.labelled)
        return self.doing is None and not any(held)

    def written(self, point: str) -> str:
        """The whole answer for her history, in the shape she is asked to keep."""
        left = f". LEFT: {self.left}" if self.left else ""
        done = ", ".join(f"#{number}" for number in self.done)
        lines = (
            f"DOING: {self.doing or 'nothing'}{left}",
            *_lines("MEAN TO", self.ahead),
            *_lines("WAITING FOR", self.waiting),
            f"DONE: {done or 'nothing'}",
            f"SAY:\n{point}",
        )
        return "\n".join(lines)


def _lines(word: str, held: tuple[Line, ...]) -> list[str]:
    return [line.written(word) for line in held] or [f"{word}: nothing"]
