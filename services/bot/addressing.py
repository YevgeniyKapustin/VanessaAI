from dataclasses import dataclass

from aiogram.types import Message as TelegramMessage

from services.bot.addressing_mentions import mention_targets
from services.bot.addressing_reply import _bot_username, extract_reply_addressing


@dataclass(frozen=True, slots=True)
class AddressingSignals:
    mentions_bot: bool = False
    mentions_other_user: bool = False
    reply_to_bot: bool = False
    reply_to_other_user: bool = False
    reply_to_sender_telegram_id: int | None = None
    reply_to_message_id: int | None = None
    reply_to_text: str | None = None
    reply_to_sender_name: str | None = None

    @property
    def directly_addressed(self) -> bool:
        return self.mentions_bot or self.reply_to_bot


def extract_addressing(message: TelegramMessage) -> AddressingSignals:
    bot = message.bot
    bot_id = bot.id if bot is not None else None
    bot_username = _bot_username(bot)
    text = message.text or message.caption or ""
    entities = (
        message.entities if message.text is not None else message.caption_entities
    )
    mentions_bot, mentions_other_user = mention_targets(
        text, entities, bot_id=bot_id, bot_username=bot_username
    )
    reply = extract_reply_addressing(message.reply_to_message, bot_id=bot_id)
    return AddressingSignals(
        mentions_bot=mentions_bot,
        mentions_other_user=mentions_other_user,
        reply_to_bot=reply.reply_to_bot,
        reply_to_other_user=reply.reply_to_other_user,
        reply_to_sender_telegram_id=reply.reply_to_sender_telegram_id,
        reply_to_message_id=reply.reply_to_message_id,
        reply_to_text=reply.reply_to_text,
        reply_to_sender_name=reply.reply_to_sender_name,
    )
