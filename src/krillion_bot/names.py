"""Show members by their current server nickname.

Results are stored by Discord user id, so a nickname change after posting
doesn't split anyone's history. The name is looked up when a leaderboard is
shown. Lookups are cached for a few minutes, so asking for the leaderboard
again doesn't hit Discord again.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import replace

from krillion_bot.storage import MemberScore

log = logging.getLogger(__name__)

# Looks up one member's current name; None means they're no longer in the
# server. May raise if Discord can't be reached.
FetchName = Callable[[int], Awaitable[str | None]]

DEFAULT_TTL_SECONDS = 600.0


class NameCache:
    def __init__(
        self,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        # member_id -> (name or None if they left, when we learned it)
        self._entries: dict[int, tuple[str | None, float]] = {}

    def remember(self, member_id: int, name: str | None) -> None:
        self._entries[member_id] = (name, self.clock())

    def _fresh(self, member_id: int) -> tuple[str | None] | None:
        """(name,) if we have a recent answer, else None."""
        entry = self._entries.get(member_id)
        if entry is None or self.clock() - entry[1] > self.ttl_seconds:
            return None
        return (entry[0],)

    def missing(self, member_ids: Iterable[int]) -> set[int]:
        """Members whose name has to be looked up again."""
        return {m for m in member_ids if self._fresh(m) is None}

    async def resolve(
        self, member_ids: Iterable[int], fetch: FetchName
    ) -> dict[int, str]:
        """Current names of the members still in the server.

        Members who left, or whose lookup failed, are left out; the caller
        keeps the stored name for them.
        """
        ids = set(member_ids)
        to_fetch = sorted(self.missing(ids))
        # Look everyone up at the same time rather than one after another.
        answers = await asyncio.gather(
            *(fetch(m) for m in to_fetch), return_exceptions=True
        )
        for member_id, answer in zip(to_fetch, answers, strict=True):
            if isinstance(answer, BaseException):
                log.warning("Could not look up member %d: %s", member_id, answer)
                continue  # not cached, so the next leaderboard tries again
            self.remember(member_id, answer)

        names: dict[int, str] = {}
        for member_id in ids:
            fresh = self._fresh(member_id)
            if fresh is not None and fresh[0] is not None:
                names[member_id] = fresh[0]
        return names


def with_names(scores: list[MemberScore], names: dict[int, str]) -> list[MemberScore]:
    """The same scores, with member_name swapped for the current name if known."""
    return [
        replace(s, member_name=names[s.member_id]) if s.member_id in names else s
        for s in scores
    ]
