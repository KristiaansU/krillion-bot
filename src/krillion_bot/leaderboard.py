"""Turn stored scores into the text the bot posts."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from krillion_bot.puzzle_day import puzzle_date
from krillion_bot.storage import MemberScore

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


# Discord's font isn't monospaced, so rows only line up if the parts that
# change in width sit inside an `inline code` box (monospaced). The place label
# is outside it, so it's padded to about the width of a medal plus a space.
# The figure space (as wide as a digit) after "4." also stops Discord from
# turning the line into a numbered list.
FIGURE_SPACE = "\u2007"
# Padding inside the code box. A no-break space, because Discord may trim
# ordinary spaces at the end of inline code.
PAD = "\u00a0"
MAX_NAME = 14  # longer nicknames are shortened so rows don't wrap


def place_label(rank: int) -> str:
    """🥇 🥈 🥉 for the podium, then "4." "5." ... roughly centred in the
    same width. Includes the gap before the next column."""
    if rank in MEDALS:
        return f"{MEDALS[rank]} "
    if rank < 10:
        return f" {rank}.{FIGURE_SPACE}"
    return f"{rank}. "


def short_name(name: str) -> str:
    """Nickname cut to MAX_NAME characters, without backticks (they'd end
    the code box)."""
    name = name.replace("`", "'")
    if len(name) > MAX_NAME:
        return name[: MAX_NAME - 1] + "…"
    return name


def ranks(values: list[Fraction]) -> list[int]:
    """Ranks for values sorted high to low; equal values share a rank (1, 1, 3)."""
    result: list[int] = []
    for position, value in enumerate(values, start=1):
        if position > 1 and value == values[position - 2]:
            result.append(result[-1])
        else:
            result.append(position)
    return result


def day_title(puzzle_number: int) -> str:
    """'Krillion #143 · Sat 5 Dec 2026'."""
    day = puzzle_date(puzzle_number)
    return f"Krillion #{puzzle_number} · {day:%a} {day.day} {day:%b %Y}"


def day_lines(scores: list[MemberScore]) -> str:
    """Leaderboard for one puzzle, highest score first."""
    if not scores:
        return "No results yet."

    ordered = sorted(scores, key=lambda s: (-s.score, s.member_name.lower()))
    places = ranks([Fraction(s.score) for s in ordered])
    names = [short_name(entry.member_name) for entry in ordered]
    name_width = max(len(name) for name in names)
    score_width = max(len(str(entry.score)) for entry in ordered)
    lines = []
    for rank, entry, name in zip(places, ordered, names, strict=True):
        score = str(entry.score).rjust(score_width, PAD)
        cell = f"{score}{PAD}{PAD}{name.ljust(name_width, PAD)}"
        lines.append(f"{place_label(rank)}`{cell}` {entry.emojis}")
    return "\n".join(lines)


@dataclass
class MemberWins:
    member_name: str
    wins: Fraction = Fraction(0)
    # (puzzle_number, share of the win) for every puzzle this member won
    days: list[tuple[int, Fraction]] = field(default_factory=list)


def count_wins(all_scores: dict[int, list[MemberScore]]) -> dict[int, MemberWins]:
    """Wins per member. A puzzle shared by N tied winners gives each 1/N."""
    totals: dict[int, MemberWins] = {}
    for puzzle_number in sorted(all_scores):
        scores = all_scores[puzzle_number]
        if not scores:
            continue
        best = max(s.score for s in scores)
        winners = [s for s in scores if s.score == best]
        share = Fraction(1, len(winners))
        for winner in winners:
            if winner.member_id not in totals:
                totals[winner.member_id] = MemberWins(winner.member_name)
            entry = totals[winner.member_id]
            entry.member_name = winner.member_name  # keep the newest name
            entry.wins += share
            entry.days.append((puzzle_number, share))
    return totals


def format_fraction(value: Fraction) -> str:
    """1 -> "1", 1/2 -> "1/2", 5/2 -> "2 1/2"."""
    whole = value.numerator // value.denominator
    rest = value - whole
    if rest == 0:
        return str(whole)
    if whole == 0:
        return f"{rest.numerator}/{rest.denominator}"
    return f"{whole} {rest.numerator}/{rest.denominator}"


def summary_lines(all_scores: dict[int, list[MemberScore]]) -> str:
    """Wins per member (most first) and the puzzles they won."""
    totals = count_wins(all_scores)
    if not totals:
        return "No results stored yet."

    ordered = sorted(totals.values(), key=lambda m: (-m.wins, m.member_name.lower()))
    places = ranks([m.wins for m in ordered])
    lines = []
    for rank, member in zip(places, ordered, strict=True):
        days = []
        for puzzle_number, share in member.days:
            if share == 1:
                days.append(f"#{puzzle_number}")
            else:
                days.append(f"#{puzzle_number} ({format_fraction(share)})")
        lines.append(
            f"{place_label(rank)}**{format_fraction(member.wins)}** "
            f"{member.member_name} · {', '.join(days)}"
        )
    return "\n".join(lines)
