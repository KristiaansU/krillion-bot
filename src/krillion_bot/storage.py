"""SQLite storage for captured Krillion results.

Each member has at most one result per puzzle: the first one they posted.
Later posts for the same puzzle are ignored, whatever they say. Discord
message ids grow over time, so "first" means "lowest message id"; that keeps
it right even when /sync finds an older post after a newer one was captured.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    message_id    INTEGER PRIMARY KEY,
    member_id     INTEGER NOT NULL,
    member_name   TEXT    NOT NULL,
    puzzle_number INTEGER NOT NULL,
    score         INTEGER NOT NULL,
    emojis        TEXT    NOT NULL,
    posted_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS posts_by_puzzle ON posts (puzzle_number, member_id);
"""


@dataclass(frozen=True)
class MemberScore:
    member_id: int
    member_name: str
    score: int
    emojis: str


class Storage:
    def __init__(self, path: str) -> None:
        # ":memory:" gives a throwaway database, which the tests use.
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def add_post(
        self,
        message_id: int,
        member_id: int,
        member_name: str,
        puzzle_number: int,
        score: int,
        emojis: tuple[str, ...],
        posted_at: datetime,
    ) -> bool:
        """Store a post if it is the member's first for this puzzle.

        Returns True if it was stored, False if the member already has an
        earlier (or this same) post for this puzzle.
        """
        row = self.conn.execute(
            "SELECT MIN(message_id) FROM posts "
            "WHERE member_id = ? AND puzzle_number = ?",
            (member_id, puzzle_number),
        ).fetchone()
        earliest = row[0]  # None when the member has no post for this puzzle
        if earliest is not None and earliest <= message_id:
            return False

        with self.conn:  # commits on success, rolls back on error
            # An older post turned up (e.g. during /sync): it replaces the newer one.
            self.conn.execute(
                "DELETE FROM posts WHERE member_id = ? AND puzzle_number = ?",
                (member_id, puzzle_number),
            )
            self.conn.execute(
                "INSERT INTO posts VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    message_id,
                    member_id,
                    member_name,
                    puzzle_number,
                    score,
                    "".join(emojis),
                    posted_at.isoformat(),
                ),
            )
        return True

    def scores_for_puzzle(self, puzzle_number: int) -> list[MemberScore]:
        """Each member's score for one puzzle."""
        return self._scores(puzzle_number).get(puzzle_number, [])

    def all_scores(self) -> dict[int, list[MemberScore]]:
        """Scores for every puzzle: {puzzle_number: [MemberScore, ...]}."""
        return self._scores(None)

    def _scores(self, only_puzzle: int | None) -> dict[int, list[MemberScore]]:
        query = "SELECT puzzle_number, member_id, score, emojis FROM posts"
        params: tuple[int, ...] = ()
        if only_puzzle is not None:
            query += " WHERE puzzle_number = ?"
            params = (only_puzzle,)
        query += " ORDER BY message_id"

        names = self._latest_names()
        seen: set[tuple[int, int]] = set()
        scores: dict[int, list[MemberScore]] = {}
        for puzzle, member_id, score, emojis in self.conn.execute(query, params):
            # Databases from older versions may hold several posts per member
            # and puzzle; the first one counts.
            if (puzzle, member_id) in seen:
                continue
            seen.add((puzzle, member_id))
            if puzzle not in scores:
                scores[puzzle] = []
            scores[puzzle].append(
                MemberScore(member_id, names[member_id], score, emojis)
            )
        return scores

    def _latest_names(self) -> dict[int, str]:
        """Each member's display name from their most recent post."""
        names: dict[int, str] = {}
        rows = self.conn.execute(
            "SELECT member_id, member_name FROM posts ORDER BY message_id"
        )
        for member_id, name in rows:
            names[member_id] = name  # later posts overwrite earlier ones
        return names
