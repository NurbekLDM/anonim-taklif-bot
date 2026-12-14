"""Userning bot bilan shaxsiy chati: taklif yozish oqimi.

ANONIMLIK: user_id faqat shu funksiyalar ichida, xotirada ishlatiladi
(a'zolikni tekshirish va kunlik limit uchun). DB'ga ham, logga ham yozilmaydi.
FSM holati (qoralama matn) MemoryStorage'da turadi — diskka tushmaydi.
"""
from __future__ import annotations

import asyncio

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import texts as T
from app.anon import DailyLimiter
from app.config import Settings
from app.db import Group, Pending, utcnow
from app.scheduling import pick_send_at
from app.tg import is_member

router = Router(name="private")
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


class Form(StatesGroup):
    writing = State()
    confirming = State()


CONFIRM_KB = InlineKeyboardMarkup(inline_keyboard=[[
    InlineKeyboardButton(text=T.BTN_SEND, callback_data="taklif:send"),
    InlineKeyboardButton(text=T.BTN_CANCEL, callback_data="taklif:cancel"),
]])


async def _safe_delete(bot: Bot, chat_id: int, message_id: int | None) -> None:
    if message_id:
        try:
            await bot.delete_message(chat_id, message_id)
        except TelegramAPIError:
            pass


ACCEPTED_TTL_SEC = 10
_background: set[asyncio.Task] = set()   # task'lar GC tomonidan yo'qolib qolmasligi uchun


def _delete_later(bot: Bot, chat_id: int, message_id: int, delay: float) -> None:
    async def _job() -> None:
        await asyncio.sleep(delay)
        await _safe_delete(bot, chat_id, message_id)

    task = asyncio.create_task(_job())
    _background.add(task)
    task.add_done_callback(_background.discard)


@router.message(CommandStart(deep_link=True))
async def start_with_code(message: Message, command: CommandObject, state: FSMContext, bot: Bot,
                          session_maker: async_sessionmaker, limiter: DailyLimiter) -> None:
    await state.clear()
    async with session_maker() as s:
        group = (await s.execute(
            select(Group).where(Group.code == (command.args or ""), Group.active.is_(True))
        )).scalar_one_or_none()

    if group is None:
        await message.answer(T.BAD_LINK)
        return
    if not await is_member(bot, group.chat_id, message.from_user.id):
        await message.answer(T.NOT_MEMBER)
        return
    if limiter.remaining(message.from_user.id) <= 0:
        await message.answer(T.LIMIT_REACHED)
        return

    await state.set_state(Form.writing)
    await state.set_data({"group_id": group.id})
    await message.answer(T.ask(group.title))


@router.message(CommandStart())
async def start_plain(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(T.HOW_TO)


@router.message(Command("cancel"))
async def cancel_cmd(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    if not data:
        await message.answer(T.NOTHING_TO_CANCEL)
        return
    await state.clear()
    await _safe_delete(bot, message.chat.id, data.get("user_msg_id"))
    await _safe_delete(bot, message.chat.id, data.get("preview_id"))
    await message.answer(T.CANCELLED)


@router.message(Form.writing, F.text)
async def got_text(message: Message, state: FSMContext, settings: Settings) -> None:
    text = message.text.strip()
    if len(text) > settings.max_length:
        await message.answer(T.too_long(settings.max_length))
        return
    if len(text) < settings.min_length:
        await message.answer(T.too_short(settings.min_length))
        return

    preview = await message.answer(T.preview(text), reply_markup=CONFIRM_KB)
    await state.update_data(text=text, user_msg_id=message.message_id, preview_id=preview.message_id)
    await state.set_state(Form.confirming)


@router.message(Form.writing)
async def got_non_text(message: Message) -> None:
    await message.answer(T.ONLY_TEXT)


@router.message(Form.confirming)
async def waiting_for_button(message: Message) -> None:
    await message.answer(T.PRESS_BUTTON)


@router.callback_query(F.data == "taklif:cancel")
async def cancel_btn(cb: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    await state.clear()
    await _safe_delete(bot, cb.message.chat.id, data.get("user_msg_id"))
    try:
        await cb.message.edit_text(T.CANCELLED)
    except TelegramAPIError:
        pass
    await cb.answer()


@router.callback_query(F.data == "taklif:send")
async def send_btn(cb: CallbackQuery, state: FSMContext, bot: Bot,
                   session_maker: async_sessionmaker, limiter: DailyLimiter) -> None:
    data = await state.get_data()
    if await state.get_state() != Form.confirming.state or "text" not in data:
        await cb.answer(T.SESSION_EXPIRED, show_alert=True)
        return

    async with session_maker() as s:
        group = await s.get(Group, data["group_id"])
        if group is None or not group.active:
            await state.clear()
            await cb.answer(T.BAD_LINK, show_alert=True)
            return
        if not await is_member(bot, group.chat_id, cb.from_user.id):
            await state.clear()
            await cb.answer(T.NOT_MEMBER, show_alert=True)
            return
        if not limiter.consume(cb.from_user.id):
            await state.clear()
            await cb.answer(T.LIMIT_REACHED, show_alert=True)
            return

        send_at = pick_send_at(
            utcnow(),
            min_hours=group.min_delay_hours, max_hours=group.max_delay_hours,
            work_start=group.work_start, work_end=group.work_end,
            weekdays_only=group.weekdays_only, tz=group.timezone,
        )
        s.add(Pending(group_id=group.id, text=data["text"], send_at=send_at))
        await s.commit()

    await state.clear()

    # Telefonda iz qolmasin: userning o'z xabarini o'chiramiz, preview o'rniga
    # matnsiz tasdiq qoldiramiz.
    await _safe_delete(bot, cb.message.chat.id, data.get("user_msg_id"))
    try:
        await cb.message.edit_text(T.ACCEPTED)
    except TelegramAPIError:
        pass
    # Tasdiq xabari ham 10 soniyadan keyin o'chadi — chatda hech narsa qolmaydi.
    _delete_later(bot, cb.message.chat.id, cb.message.message_id, ACCEPTED_TTL_SEC)
    await cb.answer()


@router.message()
async def fallback(message: Message) -> None:
    await message.answer(T.HOW_TO)
