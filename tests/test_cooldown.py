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
    assert cooldown.try_use("krillion summary", now=101) == 0


def test_waiting_does_not_restart_the_cooldown():
    cooldown = Cooldown(5)
    cooldown.try_use("sync", now=100)
    cooldown.try_use("sync", now=104)  # refused
    assert cooldown.try_use("sync", now=105) == 0
