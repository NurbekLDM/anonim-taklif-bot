"""Vaqti kelgan takliflarni guruhlarga yuboradi va DB'dan o'chiradi."""
from __future__ import annotations

import asyncio
import logging
import random
from datetime import timedelta

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramMigrateToChat,
    TelegramRetryAfter,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import texts as T
from app.db import Group, Pending, utcnow

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 6
BATCH = 20
_sysrand = random.SystemRandom()


async def deliver_due(bot: Bot, session_maker: async_sessionmaker) -> int:
    """Vaqti kelgan takliflarni yuboradi. Yuborilganlar sonini qaytaradi."""
    sent = 0
    async with session_maker() as s:
        rows = (await s.execute(
            select(Pending, Group)
            .join(Group, Pending.group_id == Group.id)
            .where(Pending.send_at <= utcnow())
            .limit(BATCH)
        )).all()
        rows = list(rows)
        _sysrand.shuffle(rows)  # bir vaqtda kelganlar yozilgan tartibda chiqmasin

        for pending, group in rows:
            try:
                if not group.active:
                    raise _GroupInactive
                await _send(bot, group, pending.text)
            except TelegramRetryAfter as e:
                await s.commit()
                await asyncio.sleep(e.retry_after)
                break
            except TelegramMigrateToChat as e:
                group.chat_id = e.migrate_to_chat_id
                await s.commit()
                continue
            except (_GroupInactive, TelegramAPIError) as e:
                # Matnni ham, guruhni ham logga yozmaymiz — faqat xato turi.
                log.warning("Yuborib bo'lmadi (%s), urinish %d", type(e).__name__, pending.attempts + 1)
                pending.attempts += 1
                if pending.attempts >= MAX_ATTEMPTS:
                    await s.delete(pending)
                else:
                    pending.send_at = utcnow() + timedelta(minutes=10 * pending.attempts)
                await s.commit()
                continue

            await s.delete(pending)
            await s.commit()
            sent += 1
    return sent


async def _send(bot: Bot, group: Group, text: str) -> None:
    try:
        await bot.send_message(group.chat_id, T.group_post(text), message_thread_id=group.thread_id)
    except TelegramBadRequest as e:
        # Topik o'chirib yuborilgan bo'lsa — umumiy chatga yuboramiz.
        if group.thread_id and "thread" in str(e).lower():
            group.thread_id = None
            await bot.send_message(group.chat_id, T.group_post(text))
        else:
            raise


class _GroupInactive(Exception):
    pass


async def sender_loop(bot: Bot, session_maker: async_sessionmaker, interval: int) -> None:
    while True:
        try:
            await deliver_due(bot, session_maker)
        except Exception as e:  # noqa: BLE001 - sikl hech qachon to'xtamasin
            log.error("Sender xatosi: %s", type(e).__name__)
        await asyncio.sleep(interval)
