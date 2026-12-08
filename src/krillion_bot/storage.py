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

-- Entries an admin removed: never stored again, even by /sync or a new post.
CREATE TABLE IF NOT EXISTS removed (
    member_id     INTEGER NOT NULL,
    puzzle_number INTEGER NOT NULL,
    PRIMARY KEY (member_id, puzzle_number)
);

-- The newest name we know for each member: their server nickname as seen
-- on a live post or a leaderboard lookup. Used when they can't be looked up
-- (e.g. they left the server). Older databases get this table on startup and
-- fall back to the name stored with their newest post.
CREATE TABLE IF NOT EXISTS member_names (
    member_id INTEGER PRIMARY KEY,
    name      TEXT    NOT NULL
);

-- Small key/value settings, e.g. when /sync last ran.
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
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
        earlier (or this same) post for this puzzle, or an admin removed
        their entry for it.
        """
        if self.is_removed(member_id, puzzle_number):
            return False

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

    def remove_entry(self, member_id: int, puzzle_number: int) -> bool:
        """Delete a member's result for a puzzle and block it from coming back.

        Returns True if there was a result to delete.
        """
        with self.conn:
            cursor = self.conn.execute(
                "DELETE FROM posts WHERE member_id = ? AND puzzle_number = ?",
                (member_id, puzzle_number),
            )
            self.conn.execute(
                "INSERT OR IGNORE INTO removed VALUES (?, ?)",
                (member_id, puzzle_number),
            )
        return cursor.rowcount > 0

    def is_removed(self, member_id: int, puzzle_number: int) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM removed WHERE member_id = ? AND puzzle_number = ?",
            (member_id, puzzle_number),
        ).fetchone()
        return row is not None

    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute(
            "SELECT value FROM meta WHERE key = ?", (key,)
        ).fetchone()
        return None if row is None else str(row[0])

    def set_meta(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))

    def save_names(self, names: dict[int, str]) -> None:
        """Remember members' current names, e.g. after a nickname change."""
        with self.conn:
            self.conn.executemany(
                "INSERT OR REPLACE INTO member_names VALUES (?, ?)", names.items()
            )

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
        """Each member's newest known name.

        That's the one saved by save_names(), or else the name on their most
        recent post. The bot swaps in live nicknames before showing them.
        """
        names: dict[int, str] = {}
        rows = self.conn.execute(
            "SELECT member_id, member_name FROM posts ORDER BY message_id"
        )
        for member_id, name in rows:
            names[member_id] = name  # later posts overwrite earlier ones
        for member_id, name in self.conn.execute("SELECT * FROM member_names"):
            names[member_id] = name
        return names
