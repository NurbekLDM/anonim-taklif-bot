import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_url: str
    daily_limit: int          # bitta user kuniga nechta taklif yubora oladi
    max_length: int           # taklif matnining maksimal uzunligi
    min_length: int
    send_interval_sec: int    # navbatdagi takliflar necha soniyada bir tekshiriladi


def load_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN .env faylida ko'rsatilmagan")
    return Settings(
        bot_token=token,
        database_url=os.getenv("DATABASE_URL", "sqlite+aiosqlite:///data/bot.db"),
        daily_limit=int(os.getenv("DAILY_LIMIT", "3")),
        max_length=int(os.getenv("MAX_LENGTH", "3000")),
        min_length=int(os.getenv("MIN_LENGTH", "5")),
        send_interval_sec=int(os.getenv("SEND_INTERVAL_SEC", "60")),
    )
