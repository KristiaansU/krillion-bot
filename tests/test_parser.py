import pytest

from krillion_bot.parser import InvalidResultError, KrillionResult, parse_result

# 100 + 60 + 80 + 10 + 0 + 30 + 100 = 380
VALID = "Krillion #143 🦐\n380\n\n🌟🦑🏮🫧⬛🐟🌟"


# --- Happy path -------------------------------------------------------------


def test_parses_a_valid_paste():
    result = parse_result(VALID)
    assert result == KrillionResult(
        puzzle_number=143,
        score=380,
        emojis=("🌟", "🦑", "🏮", "🫧", "⬛", "🐟", "🌟"),
    )


def test_perfect_score():
    result = parse_result("Krillion #1 🦐\n700\n\n🌟🌟🌟🌟🌟🌟🌟")
    assert result is not None
    assert result.score == 700


def test_zero_score_is_valid():
    result = parse_result("Krillion #12 🦐\n0\n\n⬛⬛⬛⬛⬛⬛⬛")
    assert result is not None
    assert result.score == 0


def test_black_square_with_variation_selector():
    # Some phones send ⬛ followed by an invisible U+FE0F "variation selector".
    text = "Krillion #143 🦐\n380\n\n🌟🦑🏮🫧⬛️🐟🌟"
    result = parse_result(text)
    assert result is not None
    assert result.emojis[4] == "⬛"


def test_windows_line_endings():
    result = parse_result(VALID.replace("\n", "\r\n"))
    assert result is not None
    assert result.score == 380


@pytest.mark.parametrize(
    "text",
    [
        "ugh, the fish one got me\n" + VALID,
        VALID + "\nkrillion.io",
        "ugh, the fish one got me\n" + VALID + "\nkrillion.io",
        "morning!\n\n" + VALID + "\n\nbeat that",
    ],
)
def test_finds_the_paste_inside_chat_text(text):
    # People often add a comment in the same message; we still want the score.
    assert parse_result(text) == parse_result(VALID)


def test_header_must_start_a_line():
    # "Krillion #" in the middle of a sentence is just chat, not a paste.
    assert parse_result("did you see Krillion #143 🦐 today?") is None


def test_emojis_separated_by_spaces():
    result = parse_result("Krillion #143 🦐\n380\n\n🌟 🦑 🏮 🫧 ⬛ 🐟 🌟")
    assert result is not None
    assert result.score == 380


# --- Not a Krillion message at all -> None -----------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "",
        "good morning",
        "who's playing krillion today?",
        "🌟🌟🌟🌟🌟🌟🌟",
    ],
)
def test_ordinary_chat_returns_none(text):
    assert parse_result(text) is None


# --- Looks like Krillion but broken -> InvalidResultError ---------------------


@pytest.mark.parametrize(
    "text, why",
    [
        ("Krillion #143 🦐\n390\n\n🌟🦑🏮🫧⬛🐟🌟", "score doesn't match emoji sum"),
        ("Krillion #143 🦐\n280\n\n🌟🦑🏮🫧⬛🐟", "only 6 emojis"),
        ("Krillion #143 🦐\n480\n\n🌟🦑🏮🫧⬛🐟🌟🌟", "8 emojis"),
        ("Krillion #143 🦐\n380\n\n🌟🦑🏮🍕⬛🐟🌟", "unknown emoji"),
        ("Krillion #143 🦐\n\n🌟🦑🏮🫧⬛🐟🌟", "missing score line"),
        ("Krillion #143 🦐\nlots\n\n🌟🦑🏮🫧⬛🐟🌟", "score isn't a number"),
        ("Krillion #143 🦐\n380", "no emoji line"),
        ("Krillion #143🦐\n380\n\n🌟🦑🏮🫧⬛🐟🌟", "no space before shrimp"),
        ("Krillion #143\n380\n\n🌟🦑🏮🫧⬛🐟🌟", "no shrimp"),
        ("Krillion #1_43 🦐\n380\n\n🌟🦑🏮🫧⬛🐟🌟", "underscore in puzzle number"),
        ("Krillion #143 🦐\n+380\n\n🌟🦑🏮🫧⬛🐟🌟", "score with plus sign"),
        ("Krillion #143 🦐\n٣٨٠\n\n🌟🦑🏮🫧⬛🐟🌟", "non-ASCII digits"),
        ("Krillion #143 🦐\n380\noops\n🌟🦑🏮🫧⬛🐟🌟", "third line not blank"),
        (
            "nice one\nKrillion #143 🦐\n390\n\n🌟🦑🏮🫧⬛🐟🌟\nlol",
            "broken paste inside chat",
        ),
    ],
)
def test_broken_paste_raises(text, why):
    with pytest.raises(InvalidResultError):
        parse_result(text)
