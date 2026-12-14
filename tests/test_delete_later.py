import asyncio

from app.handlers import private


class FakeBot:
    def __init__(self):
        self.deleted = []

    async def delete_message(self, chat_id, message_id):
        self.deleted.append((chat_id, message_id))

    async def delete_messages(self, chat_id, message_ids):
        self.deleted.extend((chat_id, m) for m in message_ids)


def test_accepted_message_deleted_after_delay():
    async def scenario():
        bot = FakeBot()
        private._delete_later(bot, 10, 77, 0.05)
        assert bot.deleted == []          # darhol o'chmaydi
        await asyncio.sleep(0.15)
        return bot.deleted

    assert asyncio.run(scenario()) == [(10, 77)]
