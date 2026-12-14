"""Ma'lumotlar bazasi.

ANONIMLIK QOIDASI: bu yerda hech qachon user_id, username, ism yoki
taklif yozilgan vaqt saqlanmaydi. `pending` jadvalida faqat matn, qaysi
guruhga borishi va qachon yuborilishi turadi. Yuborilgan zahoti qator o'chadi.
"""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, event
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """Naive UTC vaqt (DB'da hamma vaqtlar shu ko'rinishda saqlanadi)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_group_code() -> str:
    # 8 belgili, t.me/bot?start=... uchun ruxsat etilgan belgilar (A-Z a-z 0-9 _ -)
    return secrets.token_urlsafe(6)


class Base(DeclarativeBase):
    pass


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    thread_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, default=new_group_code)
    title: Mapped[str] = mapped_column(String(255), default="")

    min_delay_hours: Mapped[int] = mapped_column(Integer, default=2)
    max_delay_hours: Mapped[int] = mapped_column(Integer, default=30)
    # Yuborish oynasi (soat, mahalliy vaqt). 0–24 = sutkaning istalgan vaqti.
    work_start: Mapped[int] = mapped_column(Integer, default=0)
    work_end: Mapped[int] = mapped_column(Integer, default=24)
    weekdays_only: Mapped[bool] = mapped_column(Boolean, default=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Tashkent")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Pending(Base):
    __tablename__ = "pending"

    # Tasodifiy ID: autoincrement ID takliflar yozilgan tartibni ochib qo'yardi.
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid.uuid4().hex)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    send_at: Mapped[datetime] = mapped_column(DateTime(), index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)


def make_engine(url: str) -> AsyncEngine:
    if url.startswith("sqlite"):
        db_path = url.split(":///", 1)[-1]
        if db_path and db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    engine = create_async_engine(url)

    if url.startswith("sqlite"):
        @event.listens_for(engine.sync_engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - oddiy sozlama
            cur = dbapi_conn.cursor()
            # O'chirilgan takliflar fayl ichida "qoldiq" bo'lib qolmasligi uchun
            # SQLite o'chirilgan sahifalarni nollar bilan ustidan yozadi.
            cur.execute("PRAGMA secure_delete=ON")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return engine


async def init_db(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


def make_session_maker(engine: AsyncEngine) -> async_sessionmaker:
    return async_sessionmaker(engine, expire_on_commit=False)
