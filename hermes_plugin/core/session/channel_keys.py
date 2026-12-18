CHANNEL_TELEGRAM = "telegram"


def dialogue_session_key(
    *,
    channel: str | None = None,
    telegram_chat_id: int | None = None,
) -> str:
    return f"{channel or CHANNEL_TELEGRAM}:{telegram_chat_id}"


def as_session_key(chat_id: int | str | None, *, channel: str | None = None) -> str:
    if isinstance(chat_id, str):
        return chat_id
    return dialogue_session_key(channel=channel, telegram_chat_id=chat_id)
