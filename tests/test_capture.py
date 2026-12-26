import asyncio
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
    msg = SimpleNamespace(
        id=message_id,
        content=content,
        author=author,
        guild=SimpleNamespace(id=1) if in_server else None,
        channel="general",
        created_at=created_at,
        reactions=[],
    )

    async def add_reaction(emoji):
        msg.reactions.append(emoji)

    msg.add_reaction = add_reaction
    return msg


PASTE_144 = "Krillion #144 🦐\n385\n\n🌟🦑🏮🫧⬛🐟🌟"
BROKEN = "Krillion #143 🦐\n999\n\n🌟🦑🏮🫧⬛🐟🌟"


def test_captures_a_paste(bot):
    assert bot.capture(message(PASTE)) == "saved"
    assert bot.storage.scores_for_puzzle(143)[0].score == 385


def test_ignores_direct_messages(bot):
    assert bot.capture(message(PASTE, in_server=False)) is None


def test_ignores_bots(bot):
    assert bot.capture(message(PASTE, is_bot=True)) is None


def test_ignores_chat(bot):
    assert bot.capture(message("good morning")) is None
    assert bot.capture(message("did anyone do Krillion #143 yet?")) is None


@pytest.mark.parametrize(
    "text",
    [
        BROKEN,  # score doesn't match the emojis
        "Krillion #143 🦐\nabc\n\n🌟🦑🏮🫧⬛🐟🌟",  # score isn't a number
        "Krillion #143 🦐\n385\n\n🌟🦑🏮🫧⬛🐟",  # only 6 emojis
        "Krillion #143 🦐\n385",  # no emoji line
    ],
)
def test_broken_pastes_are_reported_and_not_stored(bot, text):
    assert bot.capture(message(text)) == "broken"
    assert bot.storage.scores_for_puzzle(143) == []


def test_same_message_twice_is_a_duplicate(bot):
    bot.capture(message(PASTE))
    assert bot.capture(message(PASTE)) == "duplicate"


def test_second_post_same_day_is_a_duplicate(bot):
    bot.capture(message(PASTE, message_id=1))
    assert bot.capture(message(PASTE, message_id=2)) == "duplicate"


def test_only_the_puzzle_of_the_posting_day_counts(bot):
    # 6 Dec 2026 05:00 UTC is midnight in New York (EST): #144 starts.
    before = datetime(2026, 12, 6, 4, 59, tzinfo=UTC)
    after = datetime(2026, 12, 6, 5, 0, tzinfo=UTC)
    assert (
        bot.capture(message(PASTE_144, message_id=1, created_at=before)) == "wrong_day"
    )
    assert bot.capture(message(PASTE_144, message_id=2, created_at=after)) == "saved"


def test_yesterdays_puzzle_posted_today_is_not_stored(bot):
    today = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)  # #144
    assert bot.capture(message(PASTE, created_at=today)) == "wrong_day"
    assert bot.storage.scores_for_puzzle(143) == []


def test_old_message_from_its_own_day_is_accepted(bot):
    # /sync reads old messages: #143 posted on 5 Dec (NY) is fine any time later.
    old = datetime(2026, 12, 5, 18, tzinfo=UTC)
    assert bot.capture(message(PASTE, created_at=old)) == "saved"


def test_debug_log_says_what_happened(bot, caplog):
    caplog.set_level("DEBUG", logger="krillion_bot")
    bot.capture(message(PASTE, message_id=1))
    bot.capture(message(PASTE, message_id=2))
    bot.capture(message(BROKEN, message_id=3))
    bot.capture(message(PASTE_144, message_id=4))
    lines = [r.getMessage() for r in caplog.records]
    assert lines[0].startswith("Captured #143: Anna")
    assert lines[1].startswith("Ignored #143 from Anna: already")
    assert lines[2].startswith("Skipped broken paste from Anna")
    assert lines[3] == "Ignored #144 from Anna: today is #143"


def reactions_for(bot, msg):
    asyncio.run(bot.on_message(msg))
    return msg.reactions


def test_reactions_on_live_posts(bot):
    assert reactions_for(bot, message(PASTE, message_id=1)) == ["✅"]
    assert reactions_for(bot, message(PASTE, message_id=2)) == ["❌"]
    wrong_day = message(PASTE_144, message_id=3)
    assert reactions_for(bot, wrong_day) == ["⏰"]


def test_broken_paste_gets_a_cross(bot):
    assert reactions_for(bot, message(BROKEN)) == ["❌"]


def test_removed_entry_gets_a_cross(bot):
    bot.storage.remove_entry(10, 143)
    assert reactions_for(bot, message(PASTE)) == ["❌"]


def test_no_reaction_for_chat_bots_or_dms(bot):
    assert reactions_for(bot, message("good morning")) == []
    assert reactions_for(bot, message(PASTE, is_bot=True)) == []
    assert reactions_for(bot, message(PASTE, in_server=False)) == []


def test_missing_reaction_permission_is_only_a_warning(bot, caplog):
    import discord

    msg = message(PASTE)

    async def forbidden(emoji):
        response = SimpleNamespace(status=403, reason="Forbidden")
        raise discord.Forbidden(response, "Missing Permissions")

    msg.add_reaction = forbidden
    asyncio.run(bot.on_message(msg))  # must not raise
    assert bot.storage.scores_for_puzzle(143)[0].score == 385
    assert any(r.levelname == "WARNING" for r in caplog.records)


def test_paste_posted_before_krillion_existed_is_wrong_day(bot):
    before_launch = datetime(2026, 7, 1, 12, tzinfo=UTC)
    assert bot.capture(message(PASTE, created_at=before_launch)) == "wrong_day"


def test_rescan_flag_is_used_once(tmp_path):
    from krillion_bot.bot import take_rescan_flag

    flag = tmp_path / "RESCAN_ON_NEXT_START"
    assert not take_rescan_flag(flag)
    flag.touch()
    assert take_rescan_flag(flag)
    assert not flag.exists()
    assert not take_rescan_flag(flag)


def test_help_embed_lists_every_command(bot):
    from krillion_bot.bot import help_embed

    embed = help_embed()
    names = [field.name for field in embed.fields]
    for command in bot.tree.get_commands():
        assert any(name.startswith(f"/{command.name}") for name in names)
    text = " ".join(field.value for field in embed.fields)
    assert "✅" in text and "❌" in text and "⏰" in text
    # Discord limits: 1024 characters per field value, 25 fields.
    assert all(len(field.value) <= 1024 for field in embed.fields)
    assert len(embed.fields) <= 25


def test_help_is_only_shown_to_the_caller(bot):
    command = bot.tree.get_command("krillion-help")
    sent = {}

    async def send_message(**kwargs):
        sent.update(kwargs)

    interaction = SimpleNamespace(response=SimpleNamespace(send_message=send_message))
    asyncio.run(command.callback(interaction))
    assert sent["ephemeral"] is True


def fake_interaction(manage_guild=True):
    sent = {}

    async def send_message(content=None, **kwargs):
        sent["content"] = content
        sent.update(kwargs)

    async def defer(**kwargs):
        sent["deferred"] = True

    async def followup_send(content=None, **kwargs):
        sent["followup"] = content

    interaction = SimpleNamespace(
        response=SimpleNamespace(send_message=send_message, defer=defer),
        followup=SimpleNamespace(send=followup_send),
        permissions=SimpleNamespace(manage_guild=manage_guild),
        user="admin",
    )
    return interaction, sent


ANNA = SimpleNamespace(id=10, display_name="Anna")


def test_remove_command_removes_for_good(bot):
    bot.capture(message(PASTE))
    command = bot.tree.get_command("krillion-remove")
    interaction, sent = fake_interaction()
    asyncio.run(command.callback(interaction, ANNA, "143"))
    assert sent["ephemeral"] is True
    assert "Removed Anna's result for #143" in sent["content"]
    assert bot.storage.scores_for_puzzle(143) == []
    assert bot.capture(message(PASTE, message_id=2)) == "duplicate"


def test_remove_command_needs_manage_server(bot):
    bot.capture(message(PASTE))
    command = bot.tree.get_command("krillion-remove")
    interaction, sent = fake_interaction(manage_guild=False)
    asyncio.run(command.callback(interaction, ANNA, "143"))
    assert sent["ephemeral"] is True
    assert len(bot.storage.scores_for_puzzle(143)) == 1


def test_remove_command_is_hidden_from_non_admins(bot):
    command = bot.tree.get_command("krillion-remove")
    assert command.default_permissions.manage_guild
    assert command.guild_only


def test_best_command_shows_score_day_and_current_nickname(bot):
    bot.capture(message(PASTE))
    bot.names.remember(10, "Anna 🦐")  # renamed since posting
    command = bot.tree.get_command("best")
    interaction, sent = fake_interaction()
    interaction.guild = SimpleNamespace(id=1)
    interaction.response.is_done = lambda: False
    asyncio.run(command.callback(interaction))
    assert sent["embed"].description == (
        "🥇 **385** · Anna 🦐 · 🌟🦑🏮🫧⬛🐟🌟 · Sat 5 Dec 2026 (#143)"
    )


def test_sync_runs_once_a_day(bot):
    command = bot.tree.get_command("sync")
    first, sent_first = fake_interaction()
    asyncio.run(command.callback(first))
    assert sent_first.get("deferred") is True

    second, sent_second = fake_interaction()
    asyncio.run(command.callback(second))
    assert sent_second["ephemeral"] is True
    assert "Available again <t:" in sent_second["content"]
    assert "deferred" not in sent_second
