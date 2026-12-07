"""Turn what a user types after /krillion into a puzzle number.

Accepted:
    143, #143           puzzle number
    05.12.2026          day.month.year (also 05-12-2026 or 05/12/2026)
    05.12               day.month in the current year
    today, yesterday
    3 days ago
    last week           the same weekday one week ago
"""

from __future__ import annotations

import re
from datetime import date

from krillion_bot.puzzle_day import FIRST_PUZZLE_DATE, puzzle_number_for

DATE_RE = re.compile(
    r"(?P<day>[0-9]{1,2})[.\-/](?P<month>[0-9]{1,2})(?:[.\-/](?P<year>[0-9]{4}))?"
)
DAYS_AGO_RE = re.compile(r"(?P<days>[0-9]+) days? ago")

DAYS_BACK = {
    "today": 0,
    "yesterday": 1,
    "last week": 7,
}

FIRST_DAY_TEXT = FIRST_PUZZLE_DATE.strftime("%d.%m.%Y")


class DayQueryError(ValueError):
    """The text isn't a day we understand (the message is shown to the user)."""


def resolve_puzzle(text: str, today: date) -> int:
    """Puzzle number for `text`. `today` is today's date in New York."""
    query = text.strip().lower().removeprefix("#")
    today_puzzle = puzzle_number_for(today)

    puzzle = _parse(query, today, today_puzzle)
    if puzzle is None:
        raise DayQueryError(
            f"Didn't understand {text!r}. Try 143, 05.12.2026, 05.12, "
            "yesterday or 3 days ago."
        )
    if puzzle < 1:
        raise DayQueryError(f"Krillion started with #1 on {FIRST_DAY_TEXT}.")
    if puzzle > today_puzzle:
        raise DayQueryError(f"#{puzzle} hasn't happened yet, today is #{today_puzzle}.")
    return puzzle


def _parse(query: str, today: date, today_puzzle: int) -> int | None:
    if query.isascii() and query.isdigit():
        return int(query)

    if query in DAYS_BACK:
        return today_puzzle - DAYS_BACK[query]

    match = DAYS_AGO_RE.fullmatch(query)
    if match:
        return today_puzzle - int(match["days"])

    match = DATE_RE.fullmatch(query)
    if match:
        year = int(match["year"]) if match["year"] else today.year
        try:
            day = date(year, int(match["month"]), int(match["day"]))
        except ValueError as error:
            raise DayQueryError(f"{query} isn't a real date.") from error
        if day < FIRST_PUZZLE_DATE:
            return 0  # reported as "before #1" by the caller
        return puzzle_number_for(day)

    return None
