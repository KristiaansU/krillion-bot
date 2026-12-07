"""Large simulated server: thousands of messages from many members, then /sync.

Runs the real capture + scan_history code against fake channels and compares
the stored results with an expectation computed independently from the rules:

- only valid pastes count (score matches emojis, 7 known emojis)
- a paste only counts on the New York day of its puzzle
- a member's first counted post of a puzzle wins; later ones are ignored
"""

from __future__ import annotations

import asyncio
import random
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import discord
import pytest

from krillion_bot.bot import KrillionBot
from krillion_bot.config import Config
from krillion_bot.parser import EMOJI_SCORES
from krillion_bot.puzzle_day import FIRST_PUZZLE_DATE

NEW_YORK = ZoneInfo("America/New_York")
EMOJIS = list(EMOJI_SCORES)
CHAT = [
    "good morning",
    "who's playing krillion today?",
    "the fish one got me",
    "did you see Krillion #143 🦐 today?",  # mid-sentence: chat
    "🌟🌟🌟🌟🌟🌟🌟",
    "lol",
]


def paste(puzzle: int, emojis: list[str], score: int | None = None) -> str:
    if score is None:
        score = sum(EMOJI_SCORES[e] for e in emojis)
    return f"Krillion #{puzzle} 🦐\n{score}\n\n{''.join(emojis)}"


def ny_midnight(puzzle: int) -> datetime:
    """The moment puzzle `puzzle` starts, as an aware UTC datetime."""
    day = FIRST_PUZZLE_DATE + timedelta(days=puzzle - 1)
    return datetime(day.year, day.month, day.day, tzinfo=NEW_YORK).astimezone(UTC)


class FakeChannel:
    """Mimics TextChannel.history: strictly after `after`, oldest first."""

    def __init__(self, name: str, messages: list[SimpleNamespace]) -> None:
        self.id = hash(name)
        self.name = name
        self.messages = sorted(messages, key=lambda m: m.id)
        self.history_calls = 0
        self.messages_read = 0

    async def history(self, limit=None, after=None, oldest_first=None):
        self.history_calls += 1
        assert oldest_first is True, "scan must read oldest first"
        for msg in self.messages:
            if after is None or msg.created_at > after:
                self.messages_read += 1
                yield msg


def build_server(seed: int, members: int, puzzles: range):
    """Return (messages, expected_kind) for a random but reproducible server.

    expected_kind maps message id -> "valid" | "wrong_day" | "broken" | "chat".
    """
    rng = random.Random(seed)
    messages: list[SimpleNamespace] = []
    kinds: dict[int, str] = {}
    used_ids: set[int] = set()

    def add(member: int, when: datetime, content: str, kind: str) -> None:
        message_id = discord.utils.time_snowflake(when) + rng.randrange(4096)
        while message_id in used_ids:
            message_id += 1
        used_ids.add(message_id)
        author = SimpleNamespace(id=member, bot=False, display_name=f"user{member}")
        msg = SimpleNamespace(
            id=message_id,
            content=content,
            author=author,
            guild=SimpleNamespace(id=1),
            channel="general",
            created_at=when,
            reactions=[],
        )

        async def add_reaction(emoji, msg=msg):
            msg.reactions.append(emoji)

        msg.add_reaction = add_reaction
        messages.append(msg)
        kinds[message_id] = kind

    for puzzle in puzzles:
        start = ny_midnight(puzzle)
        day_seconds = int((ny_midnight(puzzle + 1) - start).total_seconds())
        for member in range(1, members + 1):
            if rng.random() < 0.3:
                continue  # didn't play
            emojis = [rng.choice(EMOJIS) for _ in range(7)]
            when = start + timedelta(seconds=rng.randrange(day_seconds))
            roll = rng.random()
            if roll < 0.03:
                # Posted exactly at the boundary: first second of its day.
                add(member, start, paste(puzzle, emojis), "valid")
            elif roll < 0.06:
                # Posted the last second before its day: wrong day.
                add(
                    member,
                    start - timedelta(seconds=1),
                    paste(puzzle, emojis),
                    "wrong_day",
                )
            elif roll < 0.10:
                # Yesterday's puzzle posted today.
                add(member, when, paste(puzzle - 1, emojis), "wrong_day")
            elif roll < 0.14:
                add(member, when, paste(puzzle, emojis, score=999), "broken")
            elif roll < 0.18:
                text = "ugh\n" + paste(puzzle, emojis) + "\nbeat that"
                add(member, when, text, "valid")
            else:
                add(member, when, paste(puzzle, emojis), "valid")

            # Repeats and contradictions later the same day.
            if rng.random() < 0.15:
                later = when + timedelta(seconds=rng.randrange(1, 3600))
                if later < ny_midnight(puzzle + 1):
                    other = [rng.choice(EMOJIS) for _ in range(7)]
                    add(
                        member,
                        later,
                        paste(puzzle, rng.choice([emojis, other])),
                        "valid",
                    )

            # Plenty of chat.
            for _ in range(rng.randrange(0, 3)):
                chat_time = start + timedelta(seconds=rng.randrange(day_seconds))
                add(member, chat_time, rng.choice(CHAT), "chat")
    return messages, kinds


def expected_results(messages, kinds, after: datetime | None):
    """{(member, puzzle): (score, emojis)} for the first valid post per day."""
    expected: dict[tuple[int, int], tuple[int, str]] = {}
    for msg in sorted(messages, key=lambda m: m.id):
        if after is not None and msg.created_at <= after:
            continue
        if kinds[msg.id] != "valid":
            continue
        lines = [line.strip() for line in msg.content.splitlines()]
        start = next(i for i, line in enumerate(lines) if line.startswith("Krillion"))
        puzzle = int(lines[start].split("#")[1].split()[0])
        score = int(lines[start + 1])
        key = (msg.author.id, puzzle)
        if key not in expected:
            expected[key] = (score, lines[start + 3])
    return expected


def stored_results(bot):
    stored = {}
    for puzzle, scores in bot.storage.all_scores().items():
        for s in scores:
            stored[(s.member_id, puzzle)] = (s.score, s.emojis)
    return stored


def make_bot(database_path: str, channels) -> KrillionBot:
    config = Config(
        token="x",
        debug=False,
        cooldown_seconds=5,
        full_scan_on_startup=False,
        database_path=database_path,
    )
    bot = KrillionBot(config)
    bot.readable_channels = lambda: channels  # type: ignore[method-assign]
    return bot


@pytest.mark.slow
def test_full_scan_of_a_big_server(tmp_path):
    puzzles = range(1, 151)  # five months
    messages, kinds = build_server(seed=1, members=120, puzzles=puzzles)
    channel = FakeChannel("general", messages)
    bot = make_bot(str(tmp_path / "big.sqlite3"), [channel])

    started = time.perf_counter()
    new = asyncio.run(bot.scan_history(after=None))
    seconds = time.perf_counter() - started

    expected = expected_results(messages, kinds, after=None)
    assert stored_results(bot) == expected
    assert new == len(expected)
    assert all(m.reactions == [] for m in messages)  # never react during scans

    # Running it again changes nothing.
    assert asyncio.run(bot.scan_history(after=None)) == 0
    assert stored_results(bot) == expected

    db_kb = (tmp_path / "big.sqlite3").stat().st_size / 1024
    print(
        f"\n{len(messages)} messages, {len(expected)} results, "
        f"{seconds:.1f}s, {db_kb:.0f} KB"
    )
    assert seconds < 60


@pytest.mark.slow
def test_sync_window_of_seven_days(tmp_path):
    puzzles = range(1, 41)
    messages, kinds = build_server(seed=2, members=80, puzzles=puzzles)
    channel = FakeChannel("general", messages)
    bot = make_bot(str(tmp_path / "window.sqlite3"), [channel])

    now = ny_midnight(40) + timedelta(hours=15)
    since = now - timedelta(days=7)
    asyncio.run(bot.scan_history(after=since))

    expected = expected_results(messages, kinds, after=since)
    assert stored_results(bot) == expected
    oldest_stored = min(puzzle for _, puzzle in expected)
    assert oldest_stored >= 32  # nothing from before the window

    # A later full scan adds the older days and keeps the window's results,
    # except where an earlier post of the same day now wins.
    asyncio.run(bot.scan_history(after=None))
    assert stored_results(bot) == expected_results(messages, kinds, after=None)


@pytest.mark.slow
def test_live_capture_then_sync_agree(tmp_path):
    """Messages seen live (in random order gaps) and then /sync end up the same."""
    puzzles = range(100, 111)
    messages, kinds = build_server(seed=3, members=60, puzzles=puzzles)
    channel = FakeChannel("general", messages)
    bot = make_bot(str(tmp_path / "live.sqlite3"), [channel])

    rng = random.Random(3)
    # The bot was online for only part of the time: it saw a random 60% live.
    for msg in sorted(messages, key=lambda m: m.id):
        if rng.random() < 0.6:
            asyncio.run(bot.on_message(msg))

    asyncio.run(bot.scan_history(after=None))
    assert stored_results(bot) == expected_results(messages, kinds, after=None)


def test_several_channels_are_all_scanned(tmp_path):
    messages, kinds = build_server(seed=4, members=10, puzzles=range(1, 6))
    half = len(messages) // 2
    channels = [
        FakeChannel("general", messages[:half]),
        FakeChannel("other", messages[half:]),
    ]
    bot = make_bot(":memory:", channels)
    asyncio.run(bot.scan_history(after=None))
    assert stored_results(bot) == expected_results(messages, kinds, after=None)
    assert [c.history_calls for c in channels] == [1, 1]


def test_scan_logs_each_paste_and_a_summary(caplog):
    caplog.set_level("DEBUG", logger="krillion_bot")
    messages, kinds = build_server(seed=5, members=5, puzzles=range(10, 13))
    bot = make_bot(":memory:", [FakeChannel("general", messages)])
    asyncio.run(bot.scan_history(after=None))

    lines = [r.getMessage() for r in caplog.records]
    captured = [line for line in lines if line.startswith("Captured #")]
    assert len(captured) == len(expected_results(messages, kinds, after=None))
    assert lines[-1].startswith(f"Scan done: {len(captured)} added")


def test_sync_skips_messages_an_earlier_scan_already_read(tmp_path):
    messages, kinds = build_server(seed=6, members=20, puzzles=range(50, 61))
    channel = FakeChannel("general", messages)
    bot = make_bot(":memory:", [channel])
    window_start = ny_midnight(54)

    asyncio.run(bot.scan_history(after=window_start))
    first_read = channel.messages_read
    assert first_read > 0

    # Nothing new since: the second /sync reads no messages at all.
    asyncio.run(bot.scan_history(after=window_start))
    assert channel.messages_read == first_read

    # New messages after the mark are read, and only those.
    newest = max(m.created_at for m in messages)
    extra, _ = build_server(seed=7, members=3, puzzles=range(61, 62))
    later = [m for m in extra if m.created_at > newest]
    channel.messages = sorted(channel.messages + later, key=lambda m: m.id)
    asyncio.run(bot.scan_history(after=window_start))
    assert channel.messages_read == first_read + len(later)


def test_full_scan_ignores_the_marks(tmp_path):
    messages, kinds = build_server(seed=8, members=10, puzzles=range(1, 21))
    channel = FakeChannel("general", messages)
    bot = make_bot(":memory:", [channel])
    asyncio.run(bot.scan_history(after=ny_midnight(15)))  # sets the mark
    asyncio.run(bot.scan_history(after=None))  # still reads everything
    assert stored_results(bot) == expected_results(messages, kinds, after=None)
