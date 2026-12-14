"""Telegram bilan bog'liq kichik yordamchilar."""
from __future__ import annotations

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

MEMBER_STATUSES = {"creator", "administrator", "member"}


async def is_member(bot: Bot, chat_id: int, user_id: int) -> bool:
    """User guruh a'zosimi. Natija hech qayerga yozilmaydi."""
    try:
        m = await bot.get_chat_member(chat_id, user_id)
    except TelegramAPIError:
        return False
    if m.status in MEMBER_STATUSES:
        return True
    return m.status == "restricted" and bool(getattr(m, "is_member", False))


async def sent_by_admin(message: Message, bot: Bot) -> bool:
    # "Anonim admin" rejimida xabar guruh nomidan keladi
    if message.sender_chat and message.sender_chat.id == message.chat.id:
        return True
    if not message.from_user:
        return False
    try:
        m = await bot.get_chat_member(message.chat.id, message.from_user.id)
    except TelegramAPIError:
        return False
    return m.status in {"creator", "administrator"}
