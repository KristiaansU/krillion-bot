from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from krillion_bot.puzzle_day import current_puzzle_number, puzzle_date


def test_first_puzzle_date():
    assert puzzle_date(1) == date(2026, 7, 16)


def test_known_puzzle_date():
    assert puzzle_date(143) == date(2026, 12, 5)


def test_winter_switch_is_0500_utc():
    # 6 Dec 2026 is standard time (EST, UTC-5).
    assert current_puzzle_number(datetime(2026, 12, 6, 4, 59, tzinfo=UTC)) == 143
    assert current_puzzle_number(datetime(2026, 12, 6, 5, 0, tzinfo=UTC)) == 144


def test_summer_switch_is_0400_utc():
    # 16 Jul 2026 is daylight time (EDT, UTC-4).
    assert current_puzzle_number(datetime(2026, 7, 16, 4, 0, tzinfo=UTC)) == 1
    assert current_puzzle_number(datetime(2026, 7, 17, 3, 59, tzinfo=UTC)) == 1
    assert current_puzzle_number(datetime(2026, 7, 17, 4, 0, tzinfo=UTC)) == 2


def test_round_trip():
    for n in (1, 100, 143, 500):
        d = puzzle_date(n)
        noon_utc = datetime(d.year, d.month, d.day, 17, 0, tzinfo=UTC)
        assert current_puzzle_number(noon_utc) == n


def test_naive_datetime_is_rejected():
    with pytest.raises(ValueError):
        current_puzzle_number(datetime(2026, 12, 6, 12, 0))


# --- Added in review ----------------------------------------------------------


def test_before_first_puzzle_raises():
    # 16 Jul 03:59 UTC is still 15 Jul in New York, so there is no puzzle yet.
    with pytest.raises(ValueError):
        current_puzzle_number(datetime(2026, 7, 16, 3, 59, tzinfo=UTC))


def test_first_puzzle_starts_at_0400_utc():
    assert current_puzzle_number(datetime(2026, 7, 16, 4, 0, tzinfo=UTC)) == 1


def test_fall_back_day():
    # DST ends 1 Nov 2026 at 02:00 local. That midnight is still EDT (04:00 UTC),
    # but the next one is EST (05:00 UTC).
    n = (date(2026, 11, 1) - date(2026, 7, 15)).days  # 109
    assert current_puzzle_number(datetime(2026, 11, 1, 3, 59, tzinfo=UTC)) == n - 1
    assert current_puzzle_number(datetime(2026, 11, 1, 4, 0, tzinfo=UTC)) == n
    assert current_puzzle_number(datetime(2026, 11, 2, 4, 59, tzinfo=UTC)) == n
    assert current_puzzle_number(datetime(2026, 11, 2, 5, 0, tzinfo=UTC)) == n + 1


def test_spring_forward_day():
    # DST starts 14 Mar 2027. That midnight is still EST (05:00 UTC),
    # the next one is EDT (04:00 UTC).
    n = (date(2027, 3, 14) - date(2026, 7, 15)).days
    assert current_puzzle_number(datetime(2027, 3, 14, 4, 59, tzinfo=UTC)) == n - 1
    assert current_puzzle_number(datetime(2027, 3, 14, 5, 0, tzinfo=UTC)) == n
    assert current_puzzle_number(datetime(2027, 3, 15, 3, 59, tzinfo=UTC)) == n
    assert current_puzzle_number(datetime(2027, 3, 15, 4, 0, tzinfo=UTC)) == n + 1


def test_non_utc_aware_datetime():
    # Discord gives UTC, but any aware datetime should work, e.g. Riga time.
    riga = ZoneInfo("Europe/Riga")  # UTC+2 in winter
    assert current_puzzle_number(datetime(2026, 12, 6, 6, 59, tzinfo=riga)) == 143
    assert current_puzzle_number(datetime(2026, 12, 6, 7, 0, tzinfo=riga)) == 144


@pytest.mark.parametrize("n", [0, -1])
def test_puzzle_date_rejects_numbers_below_one(n):
    with pytest.raises(ValueError):
        puzzle_date(n)


def test_puzzle_number_for_date():
    from krillion_bot.puzzle_day import puzzle_number_for

    assert puzzle_number_for(date(2026, 12, 5)) == 143
    with pytest.raises(ValueError):
        puzzle_number_for(date(2026, 7, 15))
