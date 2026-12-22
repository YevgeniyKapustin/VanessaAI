"""What the model reads: who Vanessa is and what goes on in the chat."""

from .context import TurnContext
from .identity import apply_identity, identity, with_rules, without_intro
from .talk import Talk

__all__ = [
    "Talk",
    "TurnContext",
    "apply_identity",
    "identity",
    "with_rules",
    "without_intro",
]
