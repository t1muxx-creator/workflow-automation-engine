import asyncio
import logging

from aiogram import Bot, Dispatcher, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from app.integrations.telegram.callbacks import ItemAction
from app.services.approval import ApprovalService
from app.services.delivery import DeliveryService

logger = logging.getLogger(__name__)


def build_dispatcher(
    manager_chat_id: int, approval: ApprovalService, delivery: DeliveryService
) -> Dispatcher:
    router = Router()
    background: set[asyncio.Task] = set()

    @router.callback_query(ItemAction.filter())
    async def on_item_action(callback: CallbackQuery, callback_data: ItemAction) -> None:
        message = callback.message
        if not isinstance(message, Message) or message.chat.id != manager_chat_id:
            logger.warning("callback from unauthorized chat, user=%s", callback.from_user.id)
            await callback.answer("Нет доступа", show_alert=True)
            return
        if callback_data.action not in ("approve", "reject"):
            await callback.answer("Неизвестное действие", show_alert=True)
            return

        approve = callback_data.action == "approve"
        outcome = await approval.decide(callback_data.item_id, approve)

        if outcome == "not_found":
            await callback.answer("Заявка не найдена", show_alert=True)
            return
        if outcome == "already_processed":
            await callback.answer("Уже обработано", show_alert=True)
            try:
                await message.edit_reply_markup(reply_markup=None)
            except TelegramBadRequest:
                pass
            return

        await callback.answer("Одобрено" if approve else "Отклонено")
        label = "✅ <b>Одобрено</b>" if approve else "❌ <b>Отклонено</b>"
        try:
            await message.edit_text(f"{message.html_text}\n\n{label}", reply_markup=None)
        except TelegramBadRequest:
            logger.exception("failed to edit approval card item=%s", callback_data.item_id)

        if approve:
            task = asyncio.create_task(delivery.deliver(callback_data.item_id))
            background.add(task)  # ссылка, иначе задачу может собрать GC
            task.add_done_callback(background.discard)

    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    return dispatcher


def start_polling_task(dispatcher: Dispatcher, bot: Bot) -> asyncio.Task:
    task = asyncio.create_task(
        dispatcher.start_polling(bot, handle_signals=False, close_bot_session=False)
    )

    def _on_done(t: asyncio.Task) -> None:
        if not t.cancelled() and t.exception() is not None:
            logger.error("telegram polling stopped", exc_info=t.exception())

    task.add_done_callback(_on_done)
    return task