"""What a message she sends by herself leaves in her mind about that chat.

With an answer the thought comes before the words (`thought.py`). Here she writes the
same lines beside the message, or the promise she has just kept stays a promise.
"""

from __future__ import annotations

from typing import Any

from ..core.side_lines import value
from .thought import Thought

# For a tool that writes to a chat.
FIELDS: dict[str, dict[str, Any]] = {
    "mean_to": {
        "type": "string",
        "description": "Only for you: what you still mean to do in that chat after "
        "this, or `nothing`.",
    },
    "when": {
        "type": "string",
        "description": "Its moment, if it has one: local YYYY-MM-DD HH:MM.",
    },
    "waiting_for": {
        "type": "string",
        "description": "Only for you: whose word you wait for there, or `nothing`.",
    },
}
REQUIRED = ("mean_to", "waiting_for")

# For a question of her own whose answer is a message.
ASK = """

Above the answer put two lines, only for you: what you have in mind about this chat
once it is done, `nothing` where there is nothing.
MEAN TO: <what you still mean to do here>. WHEN: <YYYY-MM-DD HH:MM, if it has its moment>
WAITING FOR: <whose word you need, and about what>
SAY: <the answer>"""


def noted(args: dict[str, Any]) -> Thought:
    """A field she left out leaves that line as it was."""
    ahead, waiting = (
        None if args.get(name) is None else value(str(args[name]), 300)
        for name in REQUIRED
    )
    return Thought(
        ahead=ahead, when=value(str(args.get("when") or "")), waiting=waiting
    )
