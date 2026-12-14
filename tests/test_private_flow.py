"""Taklif oqimi oxirida bot chatida hech qanday xabar qolmasligini tekshiradi."""
import asyncio
from datetime import date
from types import SimpleNamespace

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy import func, select

from app.anon import DailyLimiter
from app.config import Settings
from app.db import Group, Pending, init_db, make_engine, make_session_maker
from app.handlers import private

CHAT = 500
USER = SimpleNamespace(id=500)


class FakeBot:
    id = 1

    def __init__(self):
        self.next_id = 100
        self.alive: set[int] = set()   # chatda ko'rinib turgan xabarlar

    def new_msg(self, text=None):
        self.next_id += 1
        self.alive.add(self.next_id)
        return FakeMessage(self, self.next_id, text)

    async def get_chat_member(self, chat_id, user_id):
        return SimpleNamespace(status="member")

    async def delete_messages(self, chat_id, ids):
        self.alive -= set(ids)

    async def delete_message(self, chat_id, mid):
        self.alive.discard(mid)


class FakeMessage:
    def __init__(self, bot, mid, text=None):
        self.bot, self.message_id, self.text = bot, mid, text
        self.chat = SimpleNamespace(id=CHAT, type="private")
        self.from_user = USER

    async def answer(self, text, **_):
        return self.bot.new_msg(text)

    async def edit_text(self, text, **_):
        self.text = text


def test_full_flow_leaves_no_messages(monkeypatch):
    monkeypatch.setattr(private, "FINAL_TTL_SEC", 0.01)

    async def scenario():
        engine = make_engine("sqlite+aiosqlite:///:memory:")
        await init_db(engine)
        sm = make_session_maker(engine)
        async with sm() as s:
            g = Group(chat_id=-100, code="KOD123", title="Ofis")
            s.add(g)
            await s.commit()

        bot = FakeBot()
        state = FSMContext(MemoryStorage(), StorageKey(bot_id=1, chat_id=CHAT, user_id=USER.id))
        limiter = DailyLimiter(3, clock=lambda: date(2026, 12, 14))
        settings = Settings("x", "", 3, 3000, 5, 60)

        start = bot.new_msg("/start KOD123")
        await private.start_with_code(start, SimpleNamespace(args="KOD123"), state, bot, sm, limiter)

        short = bot.new_msg("ha")                       # juda qisqa — xato javobi ham kuzatiladi
        await private.got_text(short, state, settings)

        text = bot.new_msg("Oshxonaga yangi choynak kerak")
        await private.got_text(text, state, settings)

        preview_id = (await state.get_data())["preview_id"]
        preview = FakeMessage(bot, preview_id)
        cb = SimpleNamespace(message=preview, from_user=USER, answer=_noop)
        await private.send_btn(cb, state, bot, sm, limiter)

        assert bot.alive == {preview_id}                # faqat "qabul qilindi" qoldi
        await asyncio.sleep(0.05)
        alive_after = set(bot.alive)

        async with sm() as s:
            pending = await s.scalar(select(func.count()).select_from(Pending))
        await engine.dispose()
        return alive_after, pending, await state.get_data()

    alive, pending, data = asyncio.run(scenario())
    assert alive == set()          # 10 soniyadan keyin chat butunlay toza
    assert pending == 1
    assert data == {}              # qoralama xotiradan ham o'chdi


async def _noop(*_a, **_k):
    return None
