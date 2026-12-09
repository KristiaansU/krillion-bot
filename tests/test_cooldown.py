from krillion_bot.cooldown import Cooldown


def test_first_use_is_allowed():
    assert Cooldown(5).try_use("krillion today", now=100) == 0


def test_second_use_waits():
    cooldown = Cooldown(5)
    cooldown.try_use("krillion today", now=100)
    assert cooldown.try_use("krillion today", now=102) == 3


def test_allowed_again_after_cooldown():
    cooldown = Cooldown(5)
    cooldown.try_use("krillion today", now=100)
    assert cooldown.try_use("krillion today", now=105) == 0


def test_different_parameters_have_separate_cooldowns():
    cooldown = Cooldown(5)
    cooldown.try_use("krillion today", now=100)
    assert cooldown.try_use("krillion yesterday", now=101) == 0


def test_waiting_does_not_restart_the_cooldown():
    cooldown = Cooldown(5)
    cooldown.try_use("sync", now=100)
    cooldown.try_use("sync", now=104)  # refused
    assert cooldown.try_use("sync", now=105) == 0


def test_once_a_day_limit():
    from datetime import UTC, datetime, timedelta

    from krillion_bot.cooldown import time_until_allowed

    day = timedelta(hours=24)
    now = datetime(2026, 12, 7, 12, tzinfo=UTC)
    assert time_until_allowed(None, now, day) is None
    assert time_until_allowed(now - timedelta(hours=25), now, day) is None
    assert time_until_allowed(now - day, now, day) is None
    assert time_until_allowed(now - timedelta(hours=20), now, day) == timedelta(hours=4)
