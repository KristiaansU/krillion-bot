import asyncio

from krillion_bot.names import NameCache, with_names
from krillion_bot.storage import MemberScore


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class FakeDiscord:
    """Pretends to be the server: member_id -> current nickname."""

    def __init__(self, nicknames, broken=()):
        self.nicknames = nicknames
        self.broken = set(broken)
        self.calls = []

    async def fetch(self, member_id):
        self.calls.append(member_id)
        if member_id in self.broken:
            raise ConnectionError("Discord is down")
        return self.nicknames.get(member_id)  # None: not in the server


def resolve(cache, ids, server):
    return asyncio.run(cache.resolve(ids, server.fetch))


def test_looks_up_current_nicknames():
    server = FakeDiscord({1: "Anna 🦐", 2: "Bob"})
    assert resolve(NameCache(), {1, 2}, server) == {1: "Anna 🦐", 2: "Bob"}


def test_member_who_left_is_left_out():
    server = FakeDiscord({1: "Anna"})
    assert resolve(NameCache(), {1, 2}, server) == {1: "Anna"}


def test_names_are_cached_until_they_expire():
    clock = FakeClock()
    cache = NameCache(ttl_seconds=60, clock=clock)
    server = FakeDiscord({1: "Anna"})
    resolve(cache, {1}, server)
    server.nicknames[1] = "Anna B"

    clock.now = 59
    assert resolve(cache, {1}, server) == {1: "Anna"}
    assert server.calls == [1]

    clock.now = 61
    assert resolve(cache, {1}, server) == {1: "Anna B"}
    assert server.calls == [1, 1]


def test_left_members_are_cached_too():
    server = FakeDiscord({})
    cache = NameCache()
    resolve(cache, {2}, server)
    resolve(cache, {2}, server)
    assert server.calls == [2]


def test_failed_lookup_is_retried_next_time():
    server = FakeDiscord({1: "Anna"}, broken={1})
    cache = NameCache()
    assert resolve(cache, {1}, server) == {}
    server.broken.clear()
    assert resolve(cache, {1}, server) == {1: "Anna"}


def test_remembered_name_needs_no_lookup():
    server = FakeDiscord({1: "old"})
    cache = NameCache()
    cache.remember(1, "Anna")
    assert cache.missing({1, 2}) == {2}
    assert resolve(cache, {1}, server) == {1: "Anna"}
    assert server.calls == []


def test_with_names_swaps_only_known_members():
    scores = [MemberScore(1, "stored", 700, ""), MemberScore(2, "Bob", 600, "")]
    assert with_names(scores, {1: "Anna"}) == [
        MemberScore(1, "Anna", 700, ""),
        MemberScore(2, "Bob", 600, ""),
    ]
