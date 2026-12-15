import uuid

from aiogram.filters.callback_data import CallbackData


class ItemAction(CallbackData, prefix="item"):
    action: str  # "approve" | "reject"
    item_id: uuid.UUID