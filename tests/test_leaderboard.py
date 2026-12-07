from fractions import Fraction

from krillion_bot.leaderboard import (
    count_wins,
    day_lines,
    day_title,
    format_fraction,
    ranks,
    summary_lines,
)
from krillion_bot.storage import MemberScore

ANNA = 1
BEN = 2
CARL = 3
DORA = 4
NAMES = {ANNA: "Anna", BEN: "Ben", CARL: "Carl", DORA: "Dora"}
ROW = "🏮⬛🐟⬛🫧🦑🦑"


def score(member_id, value, emojis=ROW):
    return MemberScore(member_id, NAMES[member_id], value, emojis)


def test_title_has_number_and_date():
    assert day_title(143) == "Krillion #143 · Sat 5 Dec 2026"


def test_ranks_share_places_on_ties():
    assert ranks([Fraction(5), Fraction(5), Fraction(3), Fraction(1)]) == [1, 1, 3, 4]


def test_day_lines_medals_scores_and_emojis():
    text = day_lines(
        [score(ANNA, 100), score(BEN, 300), score(CARL, 200), score(DORA, 50)]
    )
    # Names and scores padded with figure spaces (shown as _ here).
    assert text.replace("\u2007", "_").splitlines() == [
        f"🥇 **300** · Ben_ · {ROW}",
        f"🥈 **200** · Carl · {ROW}",
        f"🥉 **100** · Anna · {ROW}",
        f"4\ufe0f\u20e3 **_50** · Dora · {ROW}",
    ]


def test_day_lines_ties_share_a_medal():
    text = day_lines([score(ANNA, 300), score(BEN, 500), score(CARL, 500)])
    assert text.replace("\u2007", "_").splitlines() == [
        f"🥇 **500** · Ben_ · {ROW}",
        f"🥇 **500** · Carl · {ROW}",
        f"🥉 **300** · Anna · {ROW}",
    ]


def test_day_lines_empty():
    assert day_lines([]) == "No results yet."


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
        "🥇 **1 1/2** Anna · #143 (1/2), #144",
        "🥈 **1/2** Ben · #143 (1/2)",
    ]


def test_summary_empty():
    assert summary_lines({}) == "No results stored yet."


def test_place_labels():
    from krillion_bot.leaderboard import place_label

    assert [place_label(n) for n in (1, 2, 3, 4, 9, 10, 11)] == [
        "🥇",
        "🥈",
        "🥉",
        "4\ufe0f\u20e3",
        "9\ufe0f\u20e3",
        "🔟",
        "11.",
    ]
