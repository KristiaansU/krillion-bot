"""Turn stored scores into the text the bot posts."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from krillion_bot.storage import MemberScore


def today_lines(puzzle_number: int, scores: list[MemberScore]) -> str:
    """Leaderboard for one puzzle, highest score first."""
    if not scores:
        return f"No results for Krillion #{puzzle_number} yet."

    ordered = sorted(scores, key=lambda s: (-s.score, s.member_name.lower()))
    lines = [f"**Krillion #{puzzle_number}**"]
    rank = 0
    previous_score = None
    for position, entry in enumerate(ordered, start=1):
        if entry.score != previous_score:
            rank = position  # equal scores share a rank: 1, 2, 2, 4
            previous_score = entry.score
        lines.append(f"{rank}. {entry.member_name}: {entry.score}")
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
    lines = ["**Krillion wins**"]
    for member in ordered:
        days = []
        for puzzle_number, share in member.days:
            if share == 1:
                days.append(f"#{puzzle_number}")
            else:
                days.append(f"#{puzzle_number} ({format_fraction(share)})")
        lines.append(
            f"{member.member_name}: {format_fraction(member.wins)} ({', '.join(days)})"
        )
    return "\n".join(lines)
