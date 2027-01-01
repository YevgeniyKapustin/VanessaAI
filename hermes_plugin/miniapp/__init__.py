"""A screen in Telegram for the owner: what she is doing and what she knows.

The page and its data are served by the Hermes dashboard. A button in the
owner's private chat opens it, and Telegram's signature is the sign-in.
"""

from .button import show_button
from .door import register_door

__all__ = ["register_door", "show_button"]
