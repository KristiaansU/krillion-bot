"""Map between Krillion puzzle numbers, calendar days and "now".

Krillion switches to a new puzzle at midnight in New York
(America/New_York), which is 05:00 UTC in winter and 04:00 UTC in summer.
Puzzle #1 was 2026-07-16, so #143 is 2026-12-05.

EXERCISE (step 2): implement both functions so tests/test_puzzle_day.py
passes. Hint: `zoneinfo.ZoneInfo("America/New_York")` handles daylight
saving time for you; never hard-code a UTC hour.
"""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

PUZZLE_TIMEZONE = ZoneInfo("America/New_York")
FIRST_PUZZLE_DATE = date(2026, 7, 16)  # puzzle #1


def puzzle_date(puzzle_number: int) -> date:
    """The New York calendar day on which `puzzle_number` was live."""
    raise NotImplementedError("Step 2")


def current_puzzle_number(now: datetime) -> int:
    """The puzzle that is live at the moment `now`.

    `now` must be timezone-aware; raise ValueError for a naive datetime,
    because a naive time is ambiguous (whose midnight?).
    """
    raise NotImplementedError("Step 2")
