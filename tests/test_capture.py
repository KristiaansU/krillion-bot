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


def message(content, message_id=1, in_server=True, is_bot=False):
    author = SimpleNamespace(id=10, bot=is_bot, display_name="Anna")
    return SimpleNamespace(
        id=message_id,
        content=content,
        author=author,
        guild=SimpleNamespace(id=1) if in_server else None,
        created_at=datetime(2026, 12, 6, tzinfo=UTC),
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
