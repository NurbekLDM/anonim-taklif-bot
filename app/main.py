from __future__ import annotations

import asyncio
import contextlib
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeAllChatAdministrators, BotCommandScopeAllPrivateChats, ErrorEvent

from app.anon import DailyLimiter
from app.config import load_settings
from app.db import init_db, make_engine, make_session_maker
from app.handlers import group, private
from app.sender import sender_loop

log = logging.getLogger("app")


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # aiogram'ning update loglari user ma'lumotini chiqarmasin
    logging.getLogger("aiogram.event").setLevel(logging.WARNING)


async def main() -> None:
    setup_logging()
    settings = load_settings()

    engine = make_engine(settings.database_url)
    await init_db(engine)
    session_maker = make_session_maker(engine)

    bot = Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())   # qoralamalar faqat RAM'da
    dp["session_maker"] = session_maker
    dp["settings"] = settings
    dp["limiter"] = DailyLimiter(settings.daily_limit)
    dp.include_routers(group.router, private.router)

    @dp.errors()
    async def on_error(event: ErrorEvent) -> bool:
        # Traceback'da xabar matni yoki user ma'lumoti chiqib qolmasligi uchun
        # faqat xato turini yozamiz.
        log.error("Handler xatosi: %s", type(event.exception).__name__)
        return True

    await bot.set_my_commands(
        [BotCommand(command="start", description="Boshlash"),
         BotCommand(command="cancel", description="Bekor qilish")],
        scope=BotCommandScopeAllPrivateChats(),
    )
    await bot.set_my_commands(
        [BotCommand(command="setup", description="Guruhni ulash / topik ochish"),
         BotCommand(command="link", description="Taklif havolasini chiqarish"),
         BotCommand(command="status", description="Sozlamalar"),
         BotCommand(command="delay", description="Kechikish: /delay 2 30"),
         BotCommand(command="hours", description="Soatlar: /hours 9 19"),
         BotCommand(command="weekdays", description="Faqat ish kunlari: on|off"),
         BotCommand(command="off", description="To'xtatish"),
         BotCommand(command="help", description="Yordam")],
        scope=BotCommandScopeAllChatAdministrators(),
    )

    sender = asyncio.create_task(sender_loop(bot, session_maker, settings.send_interval_sec))
    log.info("Bot ishga tushdi")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        sender.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sender
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
