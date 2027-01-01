"""What her body can do in VRChat, and how the rooms there are numbered."""

from __future__ import annotations

from ..body import Place
from ..reach import FIRST_IN_APP

# The ones every avatar has in its first menu; the body knows their numbers.
PLACE = Place(
    gestures=("wave", "clap", "point", "cheer", "dance", "backflip", "sadness", "die")
)
# A group as her journal knows it, far below every one of Telegram.
ROOM = -FIRST_IN_APP - 1
TITLE = "VRChat"
