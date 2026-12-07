"""Turn stored scores into the text the bot posts."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from krillion_bot.puzzle_day import puzzle_date
from krillion_bot.storage import MemberScore

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


# Places 4-10 get keycap emojis so they're as wide as the medals.
KEYCAPS = {n: f"{n}\ufe0f\u20e3" for n in range(4, 10)} | {10: "🔟"}
# Discord's font isn't monospaced, so padding with spaces only lines rows up
# roughly. A figure space (as wide as a digit) is used because Discord doesn't
# squash it the way it can squash runs of normal spaces.
FIGURE_SPACE = "\u2007"


def place_label(rank: int) -> str:
    """🥇 🥈 🥉 for the podium, 4️⃣ ... 🔟 after that, then "11." and so on."""
    if rank in MEDALS:
        return MEDALS[rank]
    if rank in KEYCAPS:
        return KEYCAPS[rank]
    return f"{rank}."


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
    name_width = max(len(entry.member_name) for entry in ordered)
    score_width = max(len(str(entry.score)) for entry in ordered)
    lines = []
    for rank, entry in zip(places, ordered, strict=True):
        score = str(entry.score).rjust(score_width, FIGURE_SPACE)
        name = entry.member_name.ljust(name_width, FIGURE_SPACE)
        lines.append(f"{place_label(rank)} **{score}** · {name} · {entry.emojis}")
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
            f"{place_label(rank)} **{format_fraction(member.wins)}** "
            f"{member.member_name} · {', '.join(days)}"
        )
    return "\n".join(lines)
