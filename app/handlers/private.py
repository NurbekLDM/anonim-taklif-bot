"""Userning bot bilan shaxsiy chati: taklif yozish oqimi.

ANONIMLIK: user_id faqat shu funksiyalar ichida, xotirada ishlatiladi
(a'zolikni tekshirish va kunlik limit uchun). DB'ga ham, logga ham yozilmaydi.
FSM holati (qoralama matn) MemoryStorage'da turadi — diskka tushmaydi.

IZ QOLDIRMASLIK: taklif oqimidagi har bir xabar ID'si ("/start", so'rov,
xato javoblari, preview) `cleanup` ro'yxatida yig'iladi va oqim tugashi
bilan hammasi o'chiriladi. Yakuniy "qabul qilindi"/"bekor qilindi" xabari
ham bir necha soniyadan keyin o'chadi.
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

FINAL_TTL_SEC = 10      # "qabul qilindi" / "bekor qilindi" xabari
ERROR_TTL_SEC = 30      # havola xatolari (o'qib olishga ko'proq vaqt)


class Form(StatesGroup):
    writing = State()
    confirming = State()


CONFIRM_KB = InlineKeyboardMarkup(inline_keyboard=[[
    InlineKeyboardButton(text=T.BTN_SEND, callback_data="taklif:send"),
    InlineKeyboardButton(text=T.BTN_CANCEL, callback_data="taklif:cancel"),
]])


# ---------- O'chirish yordamchilari ----------

async def _safe_delete(bot: Bot, chat_id: int, message_id: int | None) -> None:
    if message_id:
        try:
            await bot.delete_message(chat_id, message_id)
        except TelegramAPIError:
            pass


async def _wipe(bot: Bot, chat_id: int, ids) -> None:
    ids = sorted({i for i in ids if i})
    if not ids:
        return
    try:
        await bot.delete_messages(chat_id, ids)
    except TelegramAPIError:
        for mid in ids:   # bulk ishlamasa — bittalab
            await _safe_delete(bot, chat_id, mid)


_background: set[asyncio.Task] = set()   # task'lar GC tomonidan yo'qolib qolmasligi uchun


def _delete_later(bot: Bot, chat_id: int, message_ids, delay: float) -> None:
    if isinstance(message_ids, int):
        message_ids = [message_ids]
    ids = list(message_ids)

    async def _job() -> None:
        await asyncio.sleep(delay)
        await _wipe(bot, chat_id, ids)

    task = asyncio.create_task(_job())
    _background.add(task)
    task.add_done_callback(_background.discard)


async def _track(state: FSMContext, *ids: int) -> None:
    data = await state.get_data()
    await state.update_data(cleanup=[*data.get("cleanup", []), *ids])


def _all_ids(data: dict) -> list[int]:
    return [*data.get("cleanup", []), data.get("user_msg_id"), data.get("preview_id")]


# ---------- Oqim ----------

@router.message(CommandStart(deep_link=True))
async def start_with_code(message: Message, command: CommandObject, state: FSMContext, bot: Bot,
                          session_maker: async_sessionmaker, limiter: DailyLimiter) -> None:
    old = await state.get_data()
    await state.clear()
    await _wipe(bot, message.chat.id, _all_ids(old))   # oldingi tugallanmagan oqim izlari

    async with session_maker() as s:
        group = (await s.execute(
            select(Group).where(Group.code == (command.args or ""), Group.active.is_(True))
        )).scalar_one_or_none()

    error = None
    if group is None:
        error = T.BAD_LINK
    elif not await is_member(bot, group.chat_id, message.from_user.id):
        error = T.NOT_MEMBER
    elif limiter.remaining(message.from_user.id) <= 0:
        error = T.LIMIT_REACHED
    if error:
        reply = await message.answer(error)
        _delete_later(bot, message.chat.id, [message.message_id, reply.message_id], ERROR_TTL_SEC)
        return

    ask = await message.answer(T.ask(group.title))
    await state.set_state(Form.writing)
    await state.set_data({"group_id": group.id, "cleanup": [message.message_id, ask.message_id]})


@router.message(CommandStart())
async def start_plain(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(T.HOW_TO)


@router.message(Command("cancel"))
async def cancel_cmd(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    if not data:
        reply = await message.answer(T.NOTHING_TO_CANCEL)
        _delete_later(bot, message.chat.id, [message.message_id, reply.message_id], FINAL_TTL_SEC)
        return
    await state.clear()
    await _wipe(bot, message.chat.id, [*_all_ids(data), message.message_id])
    reply = await message.answer(T.CANCELLED)
    _delete_later(bot, message.chat.id, reply.message_id, FINAL_TTL_SEC)


@router.message(Form.writing, F.text)
async def got_text(message: Message, state: FSMContext, settings: Settings) -> None:
    text = message.text.strip()
    error = None
    if len(text) > settings.max_length:
        error = T.too_long(settings.max_length)
    elif len(text) < settings.min_length:
        error = T.too_short(settings.min_length)
    if error:
        reply = await message.answer(error)
        await _track(state, message.message_id, reply.message_id)
        return

    preview = await message.answer(T.preview(text), reply_markup=CONFIRM_KB)
    await state.update_data(text=text, user_msg_id=message.message_id, preview_id=preview.message_id)
    await state.set_state(Form.confirming)


@router.message(Form.writing)
async def got_non_text(message: Message, state: FSMContext) -> None:
    reply = await message.answer(T.ONLY_TEXT)
    await _track(state, message.message_id, reply.message_id)


@router.message(Form.confirming)
async def waiting_for_button(message: Message, state: FSMContext) -> None:
    reply = await message.answer(T.PRESS_BUTTON)
    await _track(state, message.message_id, reply.message_id)


async def _finish(cb: CallbackQuery, state: FSMContext, bot: Bot, final_text: str) -> None:
    """Oqim izlarini o'chiradi, preview o'rniga yakuniy matnni qo'yib, uni ham keyin o'chiradi."""
    data = await state.get_data()
    await state.clear()
    chat_id = cb.message.chat.id
    await _wipe(bot, chat_id, [*data.get("cleanup", []), data.get("user_msg_id")])
    try:
        await cb.message.edit_text(final_text)
    except TelegramAPIError:
        pass
    _delete_later(bot, chat_id, cb.message.message_id, FINAL_TTL_SEC)


@router.callback_query(F.data == "taklif:cancel")
async def cancel_btn(cb: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await _finish(cb, state, bot, T.CANCELLED)
    await cb.answer()


@router.callback_query(F.data == "taklif:send")
async def send_btn(cb: CallbackQuery, state: FSMContext, bot: Bot,
                   session_maker: async_sessionmaker, limiter: DailyLimiter) -> None:
    data = await state.get_data()
    if await state.get_state() != Form.confirming.state or "text" not in data:
        await cb.answer(T.SESSION_EXPIRED, show_alert=True)
        await _safe_delete(bot, cb.message.chat.id, cb.message.message_id)
        return

    error = None
    async with session_maker() as s:
        group = await s.get(Group, data["group_id"])
        if group is None or not group.active:
            error = T.BAD_LINK
        elif not await is_member(bot, group.chat_id, cb.from_user.id):
            error = T.NOT_MEMBER
        elif not limiter.consume(cb.from_user.id):
            error = T.LIMIT_REACHED
        else:
            send_at = pick_send_at(
                utcnow(),
                min_hours=group.min_delay_hours, max_hours=group.max_delay_hours,
                work_start=group.work_start, work_end=group.work_end,
                weekdays_only=group.weekdays_only, tz=group.timezone,
            )
            s.add(Pending(group_id=group.id, text=data["text"], send_at=send_at))
            await s.commit()

    if error:
        await cb.answer(error, show_alert=True)
        await _finish(cb, state, bot, error)
        return

    await _finish(cb, state, bot, T.ACCEPTED)
    await cb.answer()


@router.message()
async def fallback(message: Message) -> None:
    await message.answer(T.HOW_TO)
