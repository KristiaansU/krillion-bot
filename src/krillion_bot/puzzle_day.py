"""Map between Krillion puzzle numbers, calendar days and "now"."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

# The puzzle switches at midnight New York time (EST/EDT).
PUZZLE_TIMEZONE = ZoneInfo("America/New_York")
FIRST_PUZZLE_DATE = date(2026, 7, 16)  # puzzle #1


def puzzle_date(puzzle_number: int) -> date:
    """The calendar day (New York time) on which a puzzle is played."""
    if puzzle_number < 1:
        raise ValueError(f"Puzzle numbers start at 1, got {puzzle_number}")

    return FIRST_PUZZLE_DATE + timedelta(days=puzzle_number - 1)


def puzzle_number_for(day: date) -> int:
    """The puzzle played on a calendar day (New York time)."""
    puzzle_number = (day - FIRST_PUZZLE_DATE).days + 1
    if puzzle_number < 1:
        raise ValueError(f"{day} is before puzzle #1")

    return puzzle_number


def today_in_new_york(now: datetime) -> date:
    """The puzzle calendar's date at the moment `now` (must be timezone-aware)."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    return now.astimezone(PUZZLE_TIMEZONE).date()


def current_puzzle_number(now: datetime) -> int:
    """The puzzle being played at the moment `now` (must be timezone-aware)."""
    return puzzle_number_for(today_in_new_york(now))
