"""Versioned wire contracts shared across VanessaAI services.

These pydantic models are the ONLY thing services exchange over the broker —
a service never imports another service's runtime code. Every message is
self-describing (``schema_version``, ``kind``, ``message_id``,
``correlation_id``) so consumers can validate, deduplicate and correlate
without any shared process state.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, ClassVar, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from vanessa.contracts.version import SCHEMA_VERSION

__all__ = [
    "SCHEMA_VERSION",
    "BrokerMessage",
    "TaskKind",
    "TaskMessage",
    "TurnImage",
    "TurnReply",
    "TurnRequest",
    "TurnStarted",
]


def _utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid4())


class BrokerMessage(BaseModel):
    """Base class for every message that crosses the broker."""

    #: Stable wire kind, unique per message type (overridden in subclasses).
    kind: ClassVar[str]

    schema_version: int = SCHEMA_VERSION
    #: Unique per logical message; consumers use it for at-least-once dedup.
    message_id: str = Field(default_factory=new_id)
    #: Links a request to its replies (RPC); doubles as the transport request id.
    correlation_id: str = Field(default_factory=new_id)
    #: UTC timestamp the producer created the message.
    timestamp: datetime = Field(default_factory=_utcnow)
    #: Distributed-trace id propagated across hops (OTel / Langfuse).
    trace_id: str | None = None
    #: For RPC: the stream the responder must publish its reply to.
    reply_to: str | None = None

    @classmethod
    def message_kind(cls) -> str:
        return cls.kind


class TurnImage(BaseModel):
    """One image attached to a turn (OpenAI-compatible base64 data URL)."""

    data_url: str = Field(min_length=1)
    mime_type: str = "image/jpeg"
    telegram_file_id: str | None = None
    #: photo | sticker | gif — drives the prompt's <attachment type="...">.
    kind: str = "photo"


class KnownChat(BaseModel):
    chat_id: int
    title: str
    chat_type: str


class TurnRequest(BrokerMessage):
    """A user message forwarded from the bot to the agent over Redis Streams."""

    kind: ClassVar[str] = "turn_request"

    channel: Literal["telegram", "vrchat"] = "telegram"
    telegram_chat_id: int | None = None
    #: The user's own message id (target for late follow-ups, e.g. Hermes).
    telegram_message_id: int | None = None
    message: str = Field(min_length=1, max_length=4096)
    sender_telegram_id: int | None = None
    chat_title: str | None = None
    chat_type: str | None = None
    known_chats: list[KnownChat] = Field(default_factory=list)
    sender_username: str | None = None
    sender_first_name: str | None = None
    sender_last_name: str | None = None
    #: The sender is another Telegram bot (an AI peer), not a person.
    sender_is_bot: bool = False
    sender_is_owner: bool = False
    mentions_bot: bool = False
    mentions_other_user: bool = False
    reply_to_bot: bool = False
    reply_to_other_user: bool = False
    reply_to_sender_telegram_id: int | None = None
    reply_to_message_id: int | None = None
    reply_to_text: str | None = Field(default=None, max_length=4096)
    reply_to_sender_name: str | None = None
    images: list[TurnImage] = Field(default_factory=list)
    #: VRChat first-person screenshot. Never mixed into ``images`` (those are
    #: user-attached Telegram photos for gate_vision / the album).
    scene_image: TurnImage | None = None
    #: Owner DM reply to a relayed question: the agents' chat and the question.
    relay_chat_id: int | None = None
    relay_chat_title: str | None = None
    relay_question: str | None = Field(default=None, max_length=4096)


class TurnStarted(BrokerMessage):
    """Emitted by the agent core the moment the decision gate passes.

    The transport (bot) uses it to switch the chat action to "typing..."
    while the real answer is composed — mirrors the HTTP SSE ``started`` event.
    """

    kind: ClassVar[str] = "turn_started"


class TurnReply(BrokerMessage):
    """The agent core's final answer for a turn (mirrors ``ChatResponse``)."""

    kind: ClassVar[str] = "turn_reply"

    action: str
    reason: str
    reply: str | None = None
    messages: list[str] | None = None
    context_count: int = 0
    relevance_score: float = 0.0
    sticker_tag: str | None = None
    #: A single emoji the bot should put on the user's message (setMessageReaction).
    reaction: str | None = None
    photo_file_id: str | None = None
    photo_data_url: str | None = None
    outbound_chat_id: int | None = None
    outbound_text: str | None = Field(default=None, max_length=4096)
    #: DM text for the owner (proxy questions only).
    owner_dm_text: str | None = Field(default=None, max_length=4096)


class TaskKind(StrEnum):
    """Fire-and-forget background task types consumed by the worker service."""

    SWEEP = "sweep"
    PORTRAIT = "portrait"
    MEMORY_EXTRACT = "memory_extract"
    METRICS_SNAPSHOT = "metrics_snapshot"
    PHOTO_CAPTION = "photo_caption"
    INBOX_NOTE = "inbox_note"
    HERMES_ASK = "hermes_ask"
    HERMES_CANCEL = "hermes_cancel"
    #: A chat reaction someone put on / removed from a message — recorded as a
    #: ``reaction`` row so the composer sees it in the session history.
    REACTION = "reaction"


class TaskMessage(BrokerMessage):
    """A fire-and-forget background task for the worker service."""

    kind: ClassVar[str] = "task"

    task: TaskKind
    #: JSON-safe payload; its schema depends on ``task``.
    payload: dict[str, Any] = Field(default_factory=dict)
    #: Optional explicit dedup key (e.g. the message id for a photo caption).
    dedup_key: str | None = None


class InboxNoteReply(BrokerMessage):
    """Worker response after saving an owner inbox note."""

    kind: ClassVar[str] = "inbox_note_reply"

    ok: bool
    path: str | None = None
    error: str | None = None
