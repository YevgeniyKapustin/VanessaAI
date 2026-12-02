from dataclasses import dataclass

from vanessa.core.messages import ImageAttachment


@dataclass(frozen=True, slots=True)
class ChatDestination:
    chat_id: int
    title: str
    chat_type: str


@dataclass(frozen=True, slots=True)
class ChatTurnInput:
    telegram_chat_id: int | None
    message: str
    sender_telegram_id: int | None
    chat_title: str | None = None
    chat_type: str | None = None
    known_chats: tuple[ChatDestination, ...] = ()
    sender_username: str | None = None
    sender_first_name: str | None = None
    sender_last_name: str | None = None
    # The sender is another Telegram bot (an AI peer), not a person.
    sender_is_bot: bool = False
    sender_is_owner: bool = False
    mentions_bot: bool = False
    mentions_other_user: bool = False
    reply_to_bot: bool = False
    reply_to_other_user: bool = False
    reply_to_sender_telegram_id: int | None = None
    reply_to_message_id: int | None = None
    reply_to_text: str | None = None
    reply_to_sender_name: str | None = None
    # Images attached to this turn (vision). Empty for plain text turns.
    # VRChat screenshots live in ``scene_image``, never here.
    images: tuple[ImageAttachment, ...] = ()
    scene_image: ImageAttachment | None = None
    channel: str = "telegram"
    # The user's own Telegram message id (target for late follow-ups).
    telegram_message_id: int | None = None
    # Broker correlation id of the turn request (dedup key fallback).
    correlation_id: str | None = None
    # A DM reply to a question Vanessa relayed: where it goes and what was asked.
    relay_chat_id: int | None = None
    relay_chat_title: str | None = None
    relay_question: str | None = None

    @property
    def has_image(self) -> bool:
        return bool(self.images)


@dataclass(frozen=True, slots=True)
class ConversationTurnResult:
    action: str
    reason: str
    reply: str | None = None
    # The reply split into the individual Telegram messages to send (1-2
    # sentence blocks, model-marked with the block marker). ``None``/empty means
    # the whole ``reply`` is delivered as a single message. ``reply`` stays the
    # marker-free full text (stored in the DB, used for metrics).
    messages: list[str] | None = None
    context_count: int = 0
    relevance_score: float = 0.0
    sticker_tag: str | None = None
    # Emoji the bot puts on the user's message (a reaction-only answer has no
    # reply text — the reaction itself is the turn's output).
    reaction: str | None = None
    # Telegram file_id of a photo the bot should re-send (compose model picked
    # one from the photo album via the [photo:<index>] marker).
    photo_file_id: str | None = None
    # Base64 data URL of the same photo (the stored bytes) — lets the bot fall
    # back to an upload when the Telegram file_id is stale at delivery time.
    photo_data_url: str | None = None
    outbound_chat_id: int | None = None
    outbound_text: str | None = None
    # Text for the owner's private chat (proxy questions only).
    owner_dm_text: str | None = None
