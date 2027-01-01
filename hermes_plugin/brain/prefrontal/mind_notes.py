"""What a message she sends by herself changes in her mind about that chat.

In an answer the thought comes before the point (`thought.py`). Here she writes the
same lines beside the message, or the promise she has just kept stays a promise.
"""

from __future__ import annotations

from typing import Any

from .thought_shape import Line, Thought
from .thought_values import numbers, plain, referred

# For a tool that writes to a chat.
FIELDS: dict[str, dict[str, Any]] = {
    "mean_to": {
        "type": "string",
        "description": "Only for you: something new you mean to do in that chat "
        "after this, or `nothing`. With `#12 ` in front it changes that item.",
    },
    "when": {
        "type": "string",
        "description": "Its moment, if it has one: local YYYY-MM-DD HH:MM.",
    },
    "waiting_for": {
        "type": "string",
        "description": "Only for you: whose word you now need there and about what, "
        "or `nothing`.",
    },
    "done": {
        "type": "string",
        "description": "Only for you: numbers of what this does or what no longer "
        "holds, or `nothing`.",
    },
}
REQUIRED = ("mean_to", "waiting_for", "done")

# For a question of her own whose answer is a message.
ASK = """

Above the answer put three lines, only for you: what it changes in what you have in
mind about this chat, `nothing` where there is nothing.
MEAN TO: <something new you will do here later>. WHEN: <YYYY-MM-DD HH:MM, if it has one>
WAITING FOR: <whose word you now need, and about what>
DONE: <numbers from `<in_your_mind>` that are done or no longer hold>
SAY: <the answer>"""


def noted(args: dict[str, Any]) -> Thought:
    """A field she left out changes nothing."""
    when = plain(str(args.get("when") or ""))
    ahead = _line(args.get("mean_to"), when)
    # The moment is of what she means to do; with nothing new, of what she waits for.
    waiting = _line(args.get("waiting_for"), "" if ahead else when)
    return Thought(ahead=ahead, waiting=waiting, done=_done(args.get("done")))


def _line(field: Any, when: str) -> tuple[Line, ...]:
    number, what = referred(plain(str(field or "")))
    return (Line(what, when, number),) if what else ()


def _done(field: Any) -> tuple[int, ...]:
    """The model may give a number or a list too."""
    given = field if isinstance(field, list) else [field]
    return tuple(number for one in given for number in numbers(str(one)))
