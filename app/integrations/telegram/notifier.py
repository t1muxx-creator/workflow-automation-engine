import logging
import uuid

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.core.config import Settings
from app.integrations.telegram.callbacks import ItemAction

logger = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, bot: Bot | None, chat_id: int | None) -> None:
        self._bot = bot
        self._chat_id = chat_id

    @property
    def enabled(self) -> bool:
        return self._bot is not None and self._chat_id is not None
    @property
    def bot(self) -> Bot | None:
        return self._bot
    
    async def send_approval_card(self, item_id: uuid.UUID, text: str) -> int | None:
        if not self.enabled:
            logger.info("telegram disabled, approval card skipped item=%s", item_id)
            return None
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✅ Approve",
                        callback_data=ItemAction(action="approve", item_id=item_id).pack(),
                    ),
                    InlineKeyboardButton(
                        text="❌ Reject",
                        callback_data=ItemAction(action="reject", item_id=item_id).pack(),
                    ),
                ]
            ]
        )
        message = await self._bot.send_message(self._chat_id, text, reply_markup=keyboard)
        return message.message_id

    async def aclose(self) -> None:
        if self._bot is not None:
            await self._bot.session.close()


def build_notifier(settings: Settings) -> TelegramNotifier:
    token = settings.TELEGRAM_BOT_TOKEN
    if token is None or not token.get_secret_value() or settings.TELEGRAM_MANAGER_CHAT_ID is None:
        return TelegramNotifier(None, None)
    bot = Bot(
        token=token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    return TelegramNotifier(bot, settings.TELEGRAM_MANAGER_CHAT_ID)