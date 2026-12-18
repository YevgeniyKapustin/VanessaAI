from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ContextMessage:
    id: int
    role: str
    content: str
    sender_telegram_id: int | None = None
    sender_name: str | None = None
    created_at: datetime | None = None
    reply_to_message_id: int | None = None
    reply_to_text: str | None = None
    reply_to_sender_telegram_id: int | None = None
    reply_to_sender_name: str | None = None
