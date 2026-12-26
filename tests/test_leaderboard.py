from fractions import Fraction

from krillion_bot.leaderboard import (
    best_lines,
    count_wins,
    day_lines,
    day_places,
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
    assert text.splitlines() == [
        f"🥇 **300** · Ben · {ROW}",
        f"🥈 **200** · Carl · {ROW}",
        f"🥉 **100** · Anna · {ROW}",
        f"4\ufe0f\u20e3 **50** · Dora · {ROW}",
    ]


def test_day_lines_ties_share_a_medal_and_first_poster_is_listed_first():
    # Posting order: Carl, Anna, Ben.
    text = day_lines([score(CARL, 500), score(ANNA, 300), score(BEN, 500)])
    assert text.splitlines() == [
        f"🥇 **500** · Carl · {ROW}",
        f"🥇 **500** · Ben · {ROW}",
        f"🥈 **300** · Anna · {ROW}",
    ]


def test_full_tie_order_ignores_names():
    # Same emojis, so post order decides: Dora posted before Anna.
    text = day_lines([score(DORA, 400), score(ANNA, 400)])
    assert [line.split(" · ")[1] for line in text.splitlines()] == ["Dora", "Anna"]


TWO_STARS = "🌟🌟⬛⬛⬛⬛⬛"  # 200
ONE_STAR = "🌟🦑🫧🫧🫧🫧⬛"  # 200
TWO_LANTERNS = "🏮🏮🐟⬛⬛⬛⬛"  # 200
THREE_SQUIDS = "🦑🦑🦑🫧🫧⬛⬛"  # 200


def test_countback_more_stars_wins_the_tie():
    # Ben posted first, but Anna has more 🌟.
    text = day_lines([score(BEN, 200, ONE_STAR), score(ANNA, 200, TWO_STARS)])
    assert text.splitlines() == [
        f"🥇 **200** · Anna · {TWO_STARS}",
        f"🥈 **200** · Ben · {ONE_STAR}",
    ]


def test_countback_goes_down_to_lanterns():
    # No 🌟 on either side, so 🏮 decides.
    text = day_lines([score(BEN, 200, THREE_SQUIDS), score(ANNA, 200, TWO_LANTERNS)])
    assert [line[0] for line in text.splitlines()] == ["🥇", "🥈"]
    assert "Anna" in text.splitlines()[0]


def test_higher_score_still_beats_countback():
    text = day_lines([score(ANNA, 200, TWO_STARS), score(BEN, 250, THREE_SQUIDS)])
    assert "Ben" in text.splitlines()[0]


def test_count_wins_uses_countback():
    wins = count_wins({143: [score(BEN, 200, ONE_STAR), score(ANNA, 200, TWO_STARS)]})
    assert wins[ANNA].wins == 1
    assert BEN not in wins


def test_day_places_dense_medals_then_numbers():
    # One gold, two silvers, then bronze, 4., 5. as in the request.
    standings = [(500,), (400,), (400,), (300,), (200,), (100,)]
    assert day_places(standings) == [1, 2, 2, 3, 4, 5]


def test_day_places_tied_bronze_then_tied_rows_get_their_own_number():
    standings = [(500,), (400,), (300,), (300,), (200,), (200,), (100,)]
    assert day_places(standings) == [1, 2, 3, 3, 4, 5, 6]


def test_day_places_everyone_tied():
    assert day_places([(300, 1), (300, 1), (300, 1)]) == [1, 1, 1]


def test_day_places_past_ten():
    assert day_places([(1000 - n,) for n in range(12)]) == list(range(1, 13))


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


def test_best_lines_one_row_per_member_with_the_day():
    text = best_lines(
        {
            143: [score(ANNA, 500), score(BEN, 300)],
            144: [score(BEN, 700), score(ANNA, 100)],
        }
    )
    assert text.splitlines() == [
        f"🥇 **700** · Ben · {ROW} · Sun 6 Dec 2026 (#144)",
        f"🥈 **500** · Anna · {ROW} · Sat 5 Dec 2026 (#143)",
    ]


def test_best_equal_results_show_the_first_day():
    # Dictionary order must not matter: /sync can add older days later.
    text = best_lines({144: [score(ANNA, 500)], 143: [score(ANNA, 500)]})
    assert text == f"🥇 **500** · Anna · {ROW} · Sat 5 Dec 2026 (#143)"


def test_best_uses_countback_between_a_members_own_days():
    text = best_lines(
        {143: [score(ANNA, 200, ONE_STAR)], 144: [score(ANNA, 200, TWO_STARS)]}
    )
    assert TWO_STARS in text and "(#144)" in text


def test_best_ties_share_a_medal_and_the_earlier_day_is_first():
    text = best_lines(
        {
            143: [score(CARL, 100), score(BEN, 500)],
            144: [score(ANNA, 500), score(CARL, 300)],
        }
    )
    rows = [line.split(" · ")[:2] for line in text.splitlines()]
    assert rows == [
        ["🥇 **500**", "Ben"],
        ["🥇 **500**", "Anna"],
        ["🥈 **300**", "Carl"],
    ]


def test_best_empty():
    assert best_lines({}) == "No results stored yet."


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
