"""Taklif guruhga qachon chiqishini tasodifiy tanlash.

1. [min, max] soat oralig'idan tasodifiy kechikish olinadi.
2. Chiqqan vaqt ish soatlariga (va kerak bo'lsa ish kunlariga) to'g'ri
   kelmasa, keyingi ish oynasi ichidagi tasodifiy daqiqaga suriladi.

Natija har doim faqat oldinga suriladi, ya'ni minimal kechikish buzilmaydi.
"""
from __future__ import annotations

import random
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

_sysrand = random.SystemRandom()


def pick_send_at(
    now_utc: datetime,
    *,
    min_hours: int,
    max_hours: int,
    work_start: int,
    work_end: int,
    weekdays_only: bool,
    tz: str,
    rng: random.Random | None = None,
) -> datetime:
    """Naive UTC vaqt qaytaradi (DB formati)."""
    rng = rng or _sysrand
    zone = ZoneInfo(tz)
    lo, hi = sorted((min_hours, max_hours))

    delay = timedelta(seconds=rng.uniform(lo * 3600, hi * 3600))
    local = (now_utc.replace(tzinfo=timezone.utc) + delay).astimezone(zone)
    local = _fit_into_window(local, zone, work_start, work_end, weekdays_only, rng)
    return local.astimezone(timezone.utc).replace(tzinfo=None)


def _fit_into_window(
    local: datetime,
    zone: ZoneInfo,
    start: int,
    end: int,
    weekdays_only: bool,
    rng: random.Random,
) -> datetime:
    if not (0 <= start < end <= 24):
        return local  # oyna o'chirilgan yoki noto'g'ri — vaqtni o'zgartirmaymiz

    for _ in range(14):
        day_ok = not weekdays_only or local.weekday() < 5
        hour = local.hour + local.minute / 60 + local.second / 3600
        if day_ok and start <= hour < end:
            return local

        day = local.date() if (day_ok and hour < start) else local.date() + timedelta(days=1)
        seconds = rng.uniform(start * 3600, end * 3600 - 1)
        local = datetime.combine(day, time(0), tzinfo=zone) + timedelta(seconds=seconds)

    return local
