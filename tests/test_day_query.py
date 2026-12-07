from datetime import date

import pytest

from krillion_bot.day_query import DayQueryError, resolve_puzzle

TODAY = date(2026, 12, 7)  # puzzle #145


@pytest.mark.parametrize(
    "text, puzzle",
    [
        ("143", 143),
        ("#143", 143),
        ("1", 1),
        ("today", 145),
        ("Today", 145),
        ("yesterday", 144),
        ("last week", 138),
        ("3 days ago", 142),
        ("1 day ago", 144),
        ("05.12.2026", 143),
        ("05-12-2026", 143),
        ("05/12/2026", 143),
        ("5.12.2026", 143),
        ("05.12", 143),
        ("16.07.2026", 1),
        ("  07.12  ", 145),
    ],
)
def test_understands(text, puzzle):
    assert resolve_puzzle(text, TODAY) == puzzle


@pytest.mark.parametrize(
    "text",
    [
        "",
        "tomorrow",
        "146",  # future
        "0",
        "08.12.2026",  # future
        "15.07.2026",  # before #1
        "31.02.2026",  # no such date
        "12.2026",
        "200 days ago",
    ],
)
def test_rejects(text):
    with pytest.raises(DayQueryError):
        resolve_puzzle(text, TODAY)


def test_day_month_uses_this_year():
    # On 7 Jan 2027, "05.12" means 5 Dec 2027, which hasn't happened yet.
    with pytest.raises(DayQueryError):
        resolve_puzzle("05.12", date(2027, 1, 7))
