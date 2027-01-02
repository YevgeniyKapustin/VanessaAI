"""What her body can do in VRChat, and how the rooms there are numbered."""

from __future__ import annotations

from ..body import Place
from ..reach import FIRST_IN_APP

# Her head does these in any avatar; what else hers can show, her body tells.
PLACE = Place(gestures=("nod", "shake"))
# A group as her journal knows it, far below every one of Telegram.
ROOM = -FIRST_IN_APP - 1
TITLE = "VRChat"
