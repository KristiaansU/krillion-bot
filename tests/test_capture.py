from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from krillion_bot.bot import KrillionBot
from krillion_bot.config import Config

PASTE = "Krillion #143 🦐\n385\n\n🌟🦑🏮🫧⬛🐟🌟"


@pytest.fixture
def bot():
    config = Config(
        token="x",
        debug=False,
        cooldown_seconds=5,
        full_scan_on_startup=False,
        database_path=":memory:",
    )
    return KrillionBot(config)


def message(
    content,
    message_id=1,
    in_server=True,
    is_bot=False,
    created_at=datetime(2026, 12, 6, tzinfo=UTC),  # 5 Dec in New York = #143
):
    author = SimpleNamespace(id=10, bot=is_bot, display_name="Anna")
    return SimpleNamespace(
        id=message_id,
        content=content,
        author=author,
        guild=SimpleNamespace(id=1) if in_server else None,
        created_at=created_at,
    )


def test_captures_a_paste(bot):
    assert bot.capture(message(PASTE))
    assert bot.storage.scores_for_puzzle(143)[0].score == 385


def test_ignores_direct_messages(bot):
    assert not bot.capture(message(PASTE, in_server=False))


def test_ignores_bots(bot):
    assert not bot.capture(message(PASTE, is_bot=True))


def test_ignores_chat_and_broken_pastes(bot):
    assert not bot.capture(message("good morning"))
    assert not bot.capture(message("Krillion #143 🦐\n999\n\n🌟🦑🏮🫧⬛🐟🌟"))


def test_same_message_twice_is_not_new(bot):
    assert bot.capture(message(PASTE))
    assert not bot.capture(message(PASTE))


def test_repeat_of_same_result_is_not_stored(bot):
    assert bot.capture(message(PASTE, message_id=1))
    assert not bot.capture(message(PASTE, message_id=2))


def test_debug_log_says_what_happened(bot, caplog):
    caplog.set_level("DEBUG", logger="krillion_bot")
    bot.capture(message(PASTE, message_id=1))
    bot.capture(message(PASTE, message_id=2))
    bot.capture(message("Krillion #143 🦐\n999\n\n🌟🦑🏮🫧⬛🐟🌟", message_id=3))
    lines = [r.getMessage() for r in caplog.records]
    assert lines[0].startswith("Captured #143: Anna")
    assert lines[1].startswith("Ignored #143 from Anna")
    assert lines[2].startswith("Skipped broken paste from Anna")


PASTE_144 = "Krillion #144 🦐\n385\n\n🌟🦑🏮🫧⬛🐟🌟"


def test_only_the_puzzle_of_the_posting_day_counts(bot):
    # 6 Dec 2026 05:00 UTC is midnight in New York (EST): #144 starts.
    before = datetime(2026, 12, 6, 4, 59, tzinfo=UTC)
    after = datetime(2026, 12, 6, 5, 0, tzinfo=UTC)
    assert not bot.capture(message(PASTE_144, message_id=1, created_at=before))
    assert bot.capture(message(PASTE_144, message_id=2, created_at=after))


def test_yesterdays_puzzle_posted_today_is_ignored(bot, caplog):
    caplog.set_level("DEBUG", logger="krillion_bot")
    today = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)  # #144
    assert not bot.capture(message(PASTE, created_at=today))  # PASTE is #143
    assert bot.storage.scores_for_puzzle(143) == []
    assert caplog.records == []  # silently


def test_old_message_from_its_own_day_is_accepted(bot):
    # /sync reads old messages: #143 posted on 5 Dec (NY) is fine any time later.
    assert bot.capture(message(PASTE, created_at=datetime(2026, 12, 5, 18, tzinfo=UTC)))
