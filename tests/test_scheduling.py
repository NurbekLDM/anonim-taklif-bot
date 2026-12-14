import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.scheduling import pick_send_at

TZ = "Asia/Tashkent"
ZONE = ZoneInfo(TZ)


def _local(naive_utc: datetime) -> datetime:
    return naive_utc.replace(tzinfo=timezone.utc).astimezone(ZONE)


def test_always_inside_window_and_after_min_delay():
    rng = random.Random(42)
    now = datetime(2026, 12, 14, 5, 0)  # naive UTC
    for _ in range(2000):
        at = pick_send_at(now, min_hours=2, max_hours=30, work_start=9, work_end=19,
                          weekdays_only=False, tz=TZ, rng=rng)
        assert at >= now + timedelta(hours=2)
        assert 9 <= _local(at).hour < 19


def test_weekdays_only_skips_weekend():
    rng = random.Random(1)
    friday_evening = datetime(2026, 12, 18, 14, 0)  # juma 19:00 Toshkent
    for _ in range(500):
        at = pick_send_at(friday_evening, min_hours=1, max_hours=40, work_start=9, work_end=19,
                          weekdays_only=True, tz=TZ, rng=rng)
        assert _local(at).weekday() < 5


def test_times_are_spread_out():
    rng = random.Random(7)
    now = datetime(2026, 12, 14, 5, 0)
    results = {pick_send_at(now, min_hours=2, max_hours=30, work_start=9, work_end=19,
                            weekdays_only=False, tz=TZ, rng=rng) for _ in range(50)}
    assert len(results) == 50
    hours = {_local(r).hour for r in results}
    assert len(hours) >= 6  # bir soatga to'planib qolmaydi


def test_window_disabled_full_day():
    rng = random.Random(3)
    now = datetime(2026, 12, 14, 5, 0)
    at = pick_send_at(now, min_hours=1, max_hours=1, work_start=0, work_end=24,
                      weekdays_only=False, tz=TZ, rng=rng)
    assert abs((at - now) - timedelta(hours=1)) < timedelta(seconds=1)
