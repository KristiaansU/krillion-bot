"""Turn a pasted Krillion result into structured data.

A paste looks like this (the score line, a blank line, then 7 emojis):

    Krillion #143 🦐
    385

    🌟🦑🏮🫧⬛🐟🌟

EXERCISE (step 1): implement `parse_result` so that `pytest` passes.
See docs/step-1-parser.md for hints.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# How many points each answer emoji is worth.
EMOJI_SCORES: dict[str, int] = {
    "🫧": 10,
    "🐟": 30,
    "🦑": 60,
    "🏮": 85,
    "🌟": 100,
    "⬛": 0,
}

ANSWERS_PER_PUZZLE = 7


class InvalidResultError(ValueError):
    """The message looks like a Krillion paste, but it doesn't add up."""


@dataclass(frozen=True)
class KrillionResult:
    puzzle_number: int
    score: int
    emojis: tuple[str, ...]  # always 7 items, each a key of EMOJI_SCORES


# Invisible char some phones append to ⬛ (U+FE0F).
INVISIBLE_CHAR = "️"

# Regex to check header
HEADER_RE = re.compile(r"Krillion #(?P<number>[0-9]+) 🦐")

# Header start of where the puzzle results are parsed
HEADER_START = "Krillion #"


def parse_result(text: str) -> KrillionResult | None:
    """Parse one Discord message.
    text = "Krillion #1 🦐\n700\n\n🌟🌟🌟🌟🌟🌟🌟"

    Returns:
        A KrillionResult if the message contains a valid Krillion paste.
        None if the message has no Krillion paste at all (ordinary chat).

    Raises:
        InvalidResultError: the message has a "Krillion #N" header but the
        rest is broken (wrong emoji count, unknown emoji, score doesn't
        match the emoji sum, missing score line, ...).
    """

    text = text.strip().replace(INVISIBLE_CHAR, "")
    lines = [line.strip() for line in text.splitlines()]

    start = next(
        (i for i, line in enumerate(lines) if line.startswith(HEADER_START)),
        None,
    )
    if start is None:
        return None

    result_lines = lines[start: start + 4]

    match result_lines:
        case [header, score_raw, "", emojis_raw]:
            if HEADER_RE.fullmatch(header) is None:
                raise InvalidResultError(f"Bad header: {header!r}")

            puzzle_number: int = _try_parse(header[10:-2])
            score: int = _try_parse(score_raw)
            emojis: tuple[str, ...] = _parse_emojis(emojis_raw)

            # Checks whether emoji total points add up
            if score != sum(EMOJI_SCORES[e] for e in emojis):
                raise InvalidResultError(f"Score {score} does not match emoji score")

            return KrillionResult(puzzle_number, score, emojis)
        case _:
            raise InvalidResultError(f"Expected 4 lines, got {len(lines)} lines")


def _try_parse(s: str) -> int:
    if not (s.isascii() and s.isdigit()):
        raise InvalidResultError(f"String is not a number: {s!r}")

    return int(s)


def _parse_emojis(emojis_raw: str) -> tuple[str, ...]:
    emojis_raw = "".join(emojis_raw.split()).strip().replace(INVISIBLE_CHAR, "")
    if len(emojis_raw) != ANSWERS_PER_PUZZLE:
        raise InvalidResultError(
            f"Invalid emoji length: {len(emojis_raw)}, for emojis: {emojis_raw}"
        )

    for char in emojis_raw:
        if char not in EMOJI_SCORES:
            raise InvalidResultError(f"Unknown emoji: {char}")

    return tuple(emojis_raw)
