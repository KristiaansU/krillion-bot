from fractions import Fraction

from krillion_bot.leaderboard import (
    count_wins,
    format_fraction,
    summary_lines,
    today_lines,
)
from krillion_bot.storage import MemberScore

ANNA = 1
BEN = 2
CARL = 3


def score(member_id, value):
    names = {ANNA: "Anna", BEN: "Ben", CARL: "Carl"}
    return MemberScore(member_id, names[member_id], value)


def test_today_sorted_highest_first_with_shared_ranks():
    text = today_lines(143, [score(ANNA, 300), score(BEN, 500), score(CARL, 500)])
    assert text.splitlines() == [
        "**Krillion #143**",
        "1. Ben: 500",
        "1. Carl: 500",
        "3. Anna: 300",
    ]


def test_today_empty():
    assert today_lines(143, []) == "No results for Krillion #143 yet."


def test_single_winner_gets_one_win():
    wins = count_wins({143: [score(ANNA, 500), score(BEN, 300)]})
    assert wins[ANNA].wins == 1
    assert BEN not in wins


def test_tie_splits_the_win():
    wins = count_wins(
        {
            143: [score(ANNA, 500), score(BEN, 500), score(CARL, 100)],
            144: [score(ANNA, 700)],
        }
    )
    assert wins[ANNA].wins == Fraction(3, 2)
    assert wins[BEN].wins == Fraction(1, 2)
    assert wins[ANNA].days == [(143, Fraction(1, 2)), (144, Fraction(1))]


def test_three_way_tie():
    wins = count_wins({143: [score(ANNA, 0), score(BEN, 0), score(CARL, 0)]})
    assert [w.wins for w in wins.values()] == [Fraction(1, 3)] * 3


def test_format_fraction():
    assert format_fraction(Fraction(2)) == "2"
    assert format_fraction(Fraction(1, 2)) == "1/2"
    assert format_fraction(Fraction(5, 2)) == "2 1/2"
    assert format_fraction(Fraction(0)) == "0"


def test_summary_text():
    text = summary_lines(
        {
            143: [score(ANNA, 500), score(BEN, 500)],
            144: [score(ANNA, 700), score(BEN, 100)],
        }
    )
    assert text.splitlines() == [
        "**Krillion wins**",
        "Anna: 1 1/2 (#143 (1/2), #144)",
        "Ben: 1/2 (#143 (1/2))",
    ]


def test_summary_empty():
    assert summary_lines({}) == "No results stored yet."
