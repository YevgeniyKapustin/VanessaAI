import re
from collections.abc import Sequence

from aiogram.types import MessageEntity


def text_mentions_username(text: str, bot_username: str) -> bool:
    if not bot_username:
        return False
    pattern = rf"(?<![\w@])@{re.escape(bot_username)}(?![\w])"
    return re.search(pattern, text, re.IGNORECASE) is not None


def text_mention_user_is_bot(entity: MessageEntity, *, bot_id: int | None) -> bool:
    user = entity.user
    if user is None or not bot_id:
        return False
    return user.id == bot_id


def mention_fragment_is_bot(
    entity: MessageEntity,
    text: str,
    *,
    bot_username: str,
) -> bool:
    if not bot_username:
        return False
    return entity.extract_from(text).casefold() == f"@{bot_username.casefold()}"


def entity_mentions_bot(
    entity: MessageEntity,
    text: str,
    *,
    bot_id: int | None,
    bot_username: str,
) -> bool:
    if entity.type == "text_mention":
        return text_mention_user_is_bot(entity, bot_id=bot_id)
    if entity.type == "mention":
        return mention_fragment_is_bot(entity, text, bot_username=bot_username)
    return False


def mention_targets(
    text: str,
    entities: Sequence[MessageEntity] | None,
    *,
    bot_id: int | None,
    bot_username: str,
) -> tuple[bool, bool]:
    """Return whether the bot and another user were tagged, respectively."""
    mentions_bot = not entities and text_mentions_username(text, bot_username)
    mentions_other_user = False
    for entity in entities or ():
        if not _has_known_mention_target(entity, bot_id=bot_id, bot_username=bot_username):
            continue
        if entity_mentions_bot(entity, text, bot_id=bot_id, bot_username=bot_username):
            mentions_bot = True
        else:
            mentions_other_user = True
    return mentions_bot, mentions_other_user


def _has_known_mention_target(
    entity: MessageEntity, *, bot_id: int | None, bot_username: str
) -> bool:
    if entity.type == "text_mention":
        return entity.user is not None and bot_id is not None
    return entity.type == "mention" and bool(bot_username)
