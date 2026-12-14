"""Guruh ichidagi admin buyruqlari va guruh hodisalari."""
from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.types import ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.utils.deep_linking import create_start_link
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import texts as T
from app.db import Group, new_group_code
from app.tg import sent_by_admin

router = Router(name="group")
router.message.filter(F.chat.type.in_({"group", "supergroup"}))

ADMIN_COMMANDS = ("setup", "link", "status", "delay", "hours", "weekdays", "off", "help")


async def _get_group(session: AsyncSession, chat_id: int) -> Group | None:
    return (await session.execute(select(Group).where(Group.chat_id == chat_id))).scalar_one_or_none()


async def _post_link(bot: Bot, group: Group) -> None:
    link = await create_start_link(bot, group.code)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=T.BTN_WRITE, url=link)]])
    post = await bot.send_message(
        group.chat_id, T.intro(link), message_thread_id=group.thread_id, reply_markup=kb,
        disable_web_page_preview=True,
    )
    try:
        await bot.pin_chat_message(group.chat_id, post.message_id, disable_notification=True)
    except TelegramAPIError:
        pass  # pin huquqi bo'lmasa ham ishlayveradi


@router.message(Command(*ADMIN_COMMANDS))
async def admin_gate(message: Message, bot: Bot, command: CommandObject,
                     session_maker: async_sessionmaker) -> None:
    if not await sent_by_admin(message, bot):
        await message.reply(T.ONLY_ADMIN)
        return

    handler = {
        "setup": _setup, "link": _link, "status": _status, "delay": _delay,
        "hours": _hours, "weekdays": _weekdays, "off": _off, "help": _help,
    }[command.command.lower()]
    await handler(message, bot, command, session_maker)


async def _setup(message: Message, bot: Bot, _cmd: CommandObject, sm: async_sessionmaker) -> None:
    chat = message.chat
    me = await bot.get_chat_member(chat.id, bot.id)
    if me.status != "administrator":
        await message.reply(T.BOT_NOT_ADMIN)
        return

    thread_id: int | None = None
    created_topic = False
    if chat.is_forum:
        if message.is_topic_message and message.message_thread_id:
            thread_id = message.message_thread_id          # mavjud topik ichida yozildi
        else:
            if not getattr(me, "can_manage_topics", False):
                await message.reply(T.NEED_TOPIC_RIGHT)
                return
            topic = await bot.create_forum_topic(chat.id, T.TOPIC_NAME)
            thread_id = topic.message_thread_id
            created_topic = True

    async with sm() as s:
        group = await _get_group(s, chat.id)
        if group is None:
            group = Group(chat_id=chat.id, code=new_group_code())
            s.add(group)
        group.thread_id = thread_id
        group.title = chat.title or ""
        group.active = True
        await s.commit()

    await _post_link(bot, group)
    await message.reply(T.setup_done(created_topic))


async def _link(message: Message, bot: Bot, _cmd: CommandObject, sm: async_sessionmaker) -> None:
    async with sm() as s:
        group = await _get_group(s, message.chat.id)
    if not group or not group.active:
        await message.reply(T.NOT_SET_UP)
        return
    await _post_link(bot, group)


async def _status(message: Message, _bot: Bot, _cmd: CommandObject, sm: async_sessionmaker) -> None:
    async with sm() as s:
        group = await _get_group(s, message.chat.id)
    await message.reply(T.status(group) if group else T.NOT_SET_UP)


def _two_ints(args: str | None) -> tuple[int, int] | None:
    try:
        a, b = (int(x) for x in (args or "").split())
    except ValueError:
        return None
    return a, b


async def _update(message: Message, sm: async_sessionmaker, **fields) -> None:
    async with sm() as s:
        group = await _get_group(s, message.chat.id)
        if not group:
            await message.reply(T.NOT_SET_UP)
            return
        for k, v in fields.items():
            setattr(group, k, v)
        await s.commit()
    await message.reply(T.SAVED + "\n\n" + T.status(group))


async def _delay(message: Message, _bot: Bot, cmd: CommandObject, sm: async_sessionmaker) -> None:
    pair = _two_ints(cmd.args)
    if not pair or not (0 <= pair[0] <= pair[1] <= 168):
        await message.reply(T.BAD_DELAY)
        return
    await _update(message, sm, min_delay_hours=pair[0], max_delay_hours=pair[1])


async def _hours(message: Message, _bot: Bot, cmd: CommandObject, sm: async_sessionmaker) -> None:
    pair = _two_ints(cmd.args)
    if not pair or not (0 <= pair[0] < pair[1] <= 24):
        await message.reply(T.BAD_HOURS)
        return
    await _update(message, sm, work_start=pair[0], work_end=pair[1])


async def _weekdays(message: Message, _bot: Bot, cmd: CommandObject, sm: async_sessionmaker) -> None:
    arg = (cmd.args or "").strip().lower()
    if arg not in {"on", "off"}:
        await message.reply(T.BAD_WEEKDAYS)
        return
    await _update(message, sm, weekdays_only=(arg == "on"))


async def _off(message: Message, _bot: Bot, _cmd: CommandObject, sm: async_sessionmaker) -> None:
    async with sm() as s:
        group = await _get_group(s, message.chat.id)
        if group:
            group.active = False
            await s.commit()
    await message.reply(T.DISABLED)


async def _help(message: Message, *_args) -> None:
    await message.reply(T.GROUP_HELP)


# ---------- Guruh hodisalari ----------

@router.message(F.migrate_to_chat_id)
async def on_migrate(message: Message, session_maker: async_sessionmaker) -> None:
    """Oddiy guruh supergroup'ga aylanganda chat_id o'zgaradi."""
    async with session_maker() as s:
        group = await _get_group(s, message.chat.id)
        if group:
            group.chat_id = message.migrate_to_chat_id
            await s.commit()


@router.my_chat_member()
async def on_bot_status(event: ChatMemberUpdated, session_maker: async_sessionmaker) -> None:
    """Bot guruhdan chiqarilsa — guruhni o'chirib qo'yamiz."""
    if event.new_chat_member.status in {"left", "kicked"}:
        async with session_maker() as s:
            group = await _get_group(s, event.chat.id)
            if group:
                group.active = False
                await s.commit()
