"""Spamga qarshi kunlik limit — user_id'ni saqlamasdan.

user_id har kuni yangidan yaratiladigan maxfiy kalit bilan HMAC qilinadi.
Hisoblagich va kalit faqat xotirada (RAM) turadi; kun almashganda ikkalasi
ham yo'q qilinadi. Shuning uchun kechagi hash'lardan userni qayta tiklab
bo'lmaydi, diskka esa umuman hech narsa yozilmaydi.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import date, datetime, timezone
from typing import Callable


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


class DailyLimiter:
    def __init__(self, limit: int, clock: Callable[[], date] = _utc_today) -> None:
        self._limit = limit
        self._clock = clock
        self._day: date | None = None
        self._key = b""
        self._counts: dict[str, int] = {}

    def _rotate(self) -> None:
        today = self._clock()
        if today != self._day:
            self._day = today
            self._key = secrets.token_bytes(32)
            self._counts = {}

    def _tag(self, user_id: int) -> str:
        return hmac.new(self._key, str(user_id).encode(), hashlib.sha256).hexdigest()

    def remaining(self, user_id: int) -> int:
        self._rotate()
        return max(0, self._limit - self._counts.get(self._tag(user_id), 0))

    def consume(self, user_id: int) -> bool:
        """Limit qolgan bo'lsa bittasini ishlatadi va True qaytaradi."""
        self._rotate()
        tag = self._tag(user_id)
        used = self._counts.get(tag, 0)
        if used >= self._limit:
            return False
        self._counts[tag] = used + 1
        return True
