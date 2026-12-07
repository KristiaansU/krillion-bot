"""SQLite storage for captured Krillion results.

Every valid paste is stored as one row, keyed by the Discord message id, so
capturing the same message twice (live and again during /sync) is harmless.

Scores are read back per member per puzzle. If one member posted different
results for the same puzzle, all of their posts for that puzzle are ignored.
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


class Storage:
    def __init__(self, path: str) -> None:
        # ":memory:" gives a mock database, which the tests use.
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
        """Store one post. Returns False if this message was already stored."""
        with self.conn:  # commits on success, rolls back on error
            cursor = self.conn.execute(
                "INSERT OR IGNORE INTO posts VALUES (?, ?, ?, ?, ?, ?, ?)",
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
        return cursor.rowcount == 1

    def scores_for_puzzle(self, puzzle_number: int) -> list[MemberScore]:
        """Each member's score for one puzzle, skipping contradicting members."""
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

        # Group every post by (puzzle, member) and collect the distinct results.
        results: dict[tuple[int, int], set[tuple[int, str]]] = {}
        for puzzle, member_id, score, emojis in self.conn.execute(query, params):
            key = (puzzle, member_id)
            if key not in results:
                results[key] = set()
            results[key].add((score, emojis))

        names = self._latest_names()

        scores: dict[int, list[MemberScore]] = {}
        for (puzzle, member_id), distinct in results.items():
            if len(distinct) > 1:
                continue  # contradicting posts: skip them all
            score, _emojis = list(distinct)[0]
            if puzzle not in scores:
                scores[puzzle] = []
            scores[puzzle].append(MemberScore(member_id, names[member_id], score))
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
