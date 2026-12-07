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


def test_stores_and_reads_back(storage):
    assert add(storage, 1, 10, 143, 700, STARS)
    assert storage.scores_for_puzzle(143) == [MemberScore(10, "Anna", 700)]


def test_same_message_twice_is_stored_once(storage):
    assert add(storage, 1, 10, 143, 700, STARS)
    assert not add(storage, 1, 10, 143, 700, STARS)
    assert len(storage.scores_for_puzzle(143)) == 1


def test_same_result_posted_twice_counts_once(storage):
    add(storage, 1, 10, 143, 700, STARS)
    add(storage, 2, 10, 143, 700, STARS)
    assert storage.scores_for_puzzle(143) == [MemberScore(10, "Anna", 700)]


def test_contradicting_posts_are_all_skipped(storage):
    add(storage, 1, 10, 143, 700, STARS)
    add(storage, 2, 10, 143, 0, BLACKS)
    add(storage, 3, 20, 143, 0, BLACKS, name="Ben")
    assert storage.scores_for_puzzle(143) == [MemberScore(20, "Ben", 0)]


def test_contradiction_only_affects_that_puzzle(storage):
    add(storage, 1, 10, 143, 700, STARS)
    add(storage, 2, 10, 143, 0, BLACKS)
    add(storage, 3, 10, 144, 700, STARS)
    assert storage.all_scores() == {144: [MemberScore(10, "Anna", 700)]}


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
    assert second.scores_for_puzzle(143) == [MemberScore(10, "Anna", 700)]
    second.close()
