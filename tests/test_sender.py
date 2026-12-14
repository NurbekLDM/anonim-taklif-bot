import asyncio
from datetime import timedelta

from sqlalchemy import func, inspect, select

from app.db import Group, Pending, init_db, make_engine, make_session_maker, utcnow
from app.sender import deliver_due


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, message_thread_id=None, **_):
        self.sent.append((chat_id, message_thread_id, text))


async def _scenario():
    engine = make_engine("sqlite+aiosqlite:///:memory:")
    await init_db(engine)
    sm = make_session_maker(engine)

    async with sm() as s:
        g = Group(chat_id=-1001, thread_id=55, title="Ofis")
        s.add(g)
        await s.flush()
        s.add_all([
            Pending(group_id=g.id, text="Oshxonaga <mikroto'lqinli> pech", send_at=utcnow() - timedelta(minutes=1)),
            Pending(group_id=g.id, text="Kelajakdagi taklif", send_at=utcnow() + timedelta(hours=5)),
        ])
        await s.commit()

    bot = FakeBot()
    sent = await deliver_due(bot, sm)

    async with sm() as s:
        left = await s.scalar(select(func.count()).select_from(Pending))

    async with engine.connect() as conn:
        cols = await conn.run_sync(lambda c: [col["name"] for col in inspect(c).get_columns("pending")])

    await engine.dispose()
    return sent, bot.sent, left, cols


def test_due_sent_and_deleted_future_kept():
    sent, messages, left, cols = asyncio.run(_scenario())
    assert sent == 1
    assert left == 1
    chat_id, thread_id, text = messages[0]
    assert (chat_id, thread_id) == (-1001, 55)
    assert "&lt;mikroto&#x27;lqinli&gt;" in text and "Anonim taklif" in text
    # pending jadvalida user yoki yozilgan vaqt haqida ustun yo'q
    assert set(cols) == {"id", "group_id", "text", "send_at", "attempts"}
