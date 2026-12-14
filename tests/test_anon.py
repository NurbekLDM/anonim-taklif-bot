from datetime import date

from app.anon import DailyLimiter


def test_limit_and_daily_reset():
    day = [date(2026, 12, 14)]
    lim = DailyLimiter(2, clock=lambda: day[0])

    assert lim.consume(111)
    assert lim.consume(111)
    assert not lim.consume(111)
    assert lim.consume(222)          # boshqa user alohida hisoblanadi
    assert lim.remaining(111) == 0

    day[0] = date(2026, 12, 15)      # yangi kun — kalit va hisob yangilanadi
    assert lim.remaining(111) == 2


def test_raw_user_id_not_kept():
    lim = DailyLimiter(3, clock=lambda: date(2026, 12, 14))
    lim.consume(987654321)
    keys = list(lim._counts)
    assert "987654321" not in keys and all("987654321" not in k for k in keys)
