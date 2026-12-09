"""Server-wide cooldown for slash commands.

The key is the exact command plus its parameters, e.g. "krillion today", so
"/krillion" and "/krillion day:yesterday" have separate cooldowns.
"""

from __future__ import annotations

from datetime import datetime, timedelta


class Cooldown:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.last_used: dict[str, float] = {}

    def try_use(self, key: str, now: float) -> float:
        """Use the command if allowed.

        Returns 0 if the command may run (and starts its cooldown), otherwise
        the number of seconds left to wait. `now` is a time in seconds, such as
        time.monotonic().
        """
        last = self.last_used.get(key)
        if last is not None and now - last < self.seconds:
            return self.seconds - (now - last)

        self.last_used[key] = now
        return 0


def time_until_allowed(
    last_run: datetime | None, now: datetime, every: timedelta
) -> timedelta | None:
    """None if a once-per-`every` action may run now, else how long to wait."""
    if last_run is None or now - last_run >= every:
        return None
    return every - (now - last_run)
