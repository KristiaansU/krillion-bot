from datetime import UTC, datetime

import pytest

from krillion_bot.storage import MemberScore, Storage

WHEN = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
STARS = ("🌟",) * 7  # 700
BLACKS = ("⬛",) * 7  # 0


@pytest.fixture
def storage():
    s = Storage(":memory:")
    yield s
    s.close()


def add(storage, message_id, member_id, puzzle, score, emojis, name="Anna"):
    return storage.add_post(message_id, member_id, name, puzzle, score, emojis, WHEN)


def anna(score, emojis, name="Anna"):
    return MemberScore(10, name, score, "".join(emojis))


def test_stores_and_reads_back(storage):
    assert add(storage, 1, 10, 143, 700, STARS)
    assert storage.scores_for_puzzle(143) == [anna(700, STARS)]


def test_same_message_twice_is_stored_once(storage):
    add(storage, 1, 10, 143, 700, STARS)
    assert not add(storage, 1, 10, 143, 700, STARS)
    assert len(storage.scores_for_puzzle(143)) == 1


def row_count(storage):
    return storage.conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]


def test_later_post_same_day_is_ignored(storage):
    add(storage, 1, 10, 143, 700, STARS)
    assert not add(storage, 2, 10, 143, 700, STARS)  # same result again
    assert not add(storage, 3, 10, 143, 0, BLACKS)  # different result
    assert storage.scores_for_puzzle(143) == [anna(700, STARS)]
    assert row_count(storage) == 1


def test_older_post_found_later_replaces_newer(storage):
    # /sync can find a member's first post after a later one was captured live.
    add(storage, 5, 10, 143, 0, BLACKS)
    assert add(storage, 2, 10, 143, 700, STARS)
    assert storage.scores_for_puzzle(143) == [anna(700, STARS)]
    assert row_count(storage) == 1


def test_other_members_are_independent(storage):
    add(storage, 1, 10, 143, 700, STARS)
    assert add(storage, 2, 20, 143, 0, BLACKS, name="Ben")
    assert len(storage.scores_for_puzzle(143)) == 2


def test_same_result_on_another_day_is_stored(storage):
    add(storage, 1, 10, 143, 700, STARS)
    assert add(storage, 2, 10, 144, 700, STARS)


def test_old_database_with_several_posts_uses_the_first(storage):
    for message_id, score, emojis in [(1, 700, STARS), (2, 0, BLACKS)]:
        storage.conn.execute(
            "INSERT INTO posts VALUES (?, 10, 'Anna', 143, ?, ?, '')",
            (message_id, score, "".join(emojis)),
        )
    assert storage.scores_for_puzzle(143) == [anna(700, STARS)]


def test_newest_display_name_is_used(storage):
    add(storage, 1, 10, 143, 700, STARS, name="Anna")
    add(storage, 2, 10, 144, 700, STARS, name="Anna B")
    assert storage.scores_for_puzzle(143)[0].member_name == "Anna B"


def test_unknown_puzzle_is_empty(storage):
    assert storage.scores_for_puzzle(999) == []


def test_data_survives_reopening(tmp_path):
    path = str(tmp_path / "test.sqlite3")
    first = Storage(path)
    add(first, 1, 10, 143, 700, STARS)
    first.close()

    second = Storage(path)
    assert second.scores_for_puzzle(143) == [anna(700, STARS)]
    second.close()


def test_removed_entry_is_deleted_and_never_comes_back(storage):
    add(storage, 1, 10, 143, 700, STARS)
    assert storage.remove_entry(10, 143)
    assert storage.scores_for_puzzle(143) == []
    assert not add(storage, 2, 10, 143, 0, BLACKS)  # a new post
    assert not add(storage, 1, 10, 143, 700, STARS)  # /sync re-reading it
    assert storage.scores_for_puzzle(143) == []


def test_remove_only_affects_that_member_and_day(storage):
    add(storage, 1, 10, 143, 700, STARS)
    add(storage, 2, 20, 143, 0, BLACKS, name="Ben")
    add(storage, 3, 10, 144, 700, STARS)
    storage.remove_entry(10, 143)
    assert [s.member_id for s in storage.scores_for_puzzle(143)] == [20]
    assert len(storage.scores_for_puzzle(144)) == 1


def test_remove_without_a_result_still_blocks_the_day(storage):
    assert not storage.remove_entry(10, 143)
    assert not add(storage, 1, 10, 143, 700, STARS)


def test_meta_values(storage):
    assert storage.get_meta("last_sync") is None
    storage.set_meta("last_sync", "a")
    storage.set_meta("last_sync", "b")
    assert storage.get_meta("last_sync") == "b"


def test_saved_name_beats_name_on_posts(storage):
    add(storage, 1, 10, 143, 700, STARS, name="Anna")
    storage.save_names({10: "Anna 🦐"})
    assert storage.scores_for_puzzle(143)[0].member_name == "Anna 🦐"
    storage.save_names({10: "Anna 2"})
    assert storage.scores_for_puzzle(143)[0].member_name == "Anna 2"


def test_old_database_gets_names_table(tmp_path):
    path = str(tmp_path / "old.sqlite3")
    old = Storage(path)
    add(old, 1, 10, 143, 700, STARS)
    old.conn.execute("DROP TABLE member_names")  # like a database from before
    old.close()

    reopened = Storage(path)
    assert reopened.scores_for_puzzle(143) == [anna(700, STARS)]
    reopened.save_names({10: "Anna B"})
    assert reopened.scores_for_puzzle(143)[0].member_name == "Anna B"
    reopened.close()


def test_scores_come_back_in_posting_order(storage):
    # /sync can store an older post after a newer one; order is by message id.
    add(storage, 30, 3, 143, 700, STARS, name="Carl")
    add(storage, 10, 1, 143, 700, STARS, name="Anna")
    add(storage, 20, 2, 143, 0, BLACKS, name="Ben")
    names = [s.member_name for s in storage.scores_for_puzzle(143)]
    assert names == ["Anna", "Ben", "Carl"]
