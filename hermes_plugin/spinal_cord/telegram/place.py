"""What her body can do in Telegram."""

from __future__ import annotations

from ..body import Place

# Of the emoji Telegram lets a bot put on a message.
_REACTIONS = (
    "👍 👎 ❤ 🔥 🥰 👏 😁 🤔 🤯 😱 🤬 😢 🎉 🤩 🤮 💩 🙏 👌 🤡 🥱 😍 💯 🤣 ⚡ 🏆 💔 🤨 😐 😭 "
    "🤓 👻 👀 🎃 🙈 😇 😨 🤝 🤗 🫡 🥹 🤪 😎"
)
PLACE = Place(
    reactions=tuple(_REACTIONS.split()),
    stickers=True,
    pictures=True,
    buttons=True,
    voice=True,
)
