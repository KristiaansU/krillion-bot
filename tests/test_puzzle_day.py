from datetime import date, datetime, timezone

import pytest

from krillion_bot.puzzle_day import current_puzzle_number, puzzle_date

UTC = timezone.utc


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
