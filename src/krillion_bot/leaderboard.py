"""Turn stored scores into the text the bot posts."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from krillion_bot.parser import EMOJI_SCORES
from krillion_bot.puzzle_day import puzzle_date
from krillion_bot.storage import MemberScore

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


# Places 4-10 get keycap emojis so they're as wide as the medals.
KEYCAPS = {n: f"{n}\ufe0f\u20e3" for n in range(4, 10)} | {10: "🔟"}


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
    return f"Krillion #{puzzle_number} · {day_text(puzzle_number)}"


def day_text(puzzle_number: int) -> str:
    """'Sat 5 Dec 2026'."""
    day = puzzle_date(puzzle_number)
    return f"{day:%a} {day.day} {day:%b %Y}"


# Countback order for equal scores: most 🌟, then 🏮, 🦑, 🐟, 🫧 (⬛ is worth 0).
COUNTBACK = sorted(
    (e for e, points in EMOJI_SCORES.items() if points > 0),
    key=lambda e: -EMOJI_SCORES[e],
)


def standing(entry: MemberScore) -> tuple[int, ...]:
    """What decides a day's ranking: score, then the countback emoji counts.

    Bigger is better. Two players with equal standings are fully tied.
    """
    return (entry.score, *(entry.emojis.count(e) for e in COUNTBACK))


def day_places(standings: list[tuple[int, ...]]) -> list[int]:
    """Place numbers for one day's rows, already sorted best first.

    The top three distinct standings get medal places 1, 2, 3, shared by
    everyone fully tied on them (e.g. one gold, two silvers, then bronze).
    Rows below the medals count on from 4, one number each, even when tied:
    the earlier post is already listed first.
    """
    places: list[int] = []
    medal = 0  # 1-3 while handing out medals, 4 once they're all gone
    next_place = 4
    for position, value in enumerate(standings):
        if medal <= 3 and (position == 0 or value != standings[position - 1]):
            medal += 1
        if medal <= 3:
            places.append(medal)
        else:
            places.append(next_place)
            next_place += 1
    return places


def day_lines(scores: list[MemberScore]) -> str:
    """Leaderboard for one puzzle, best first.

    Equal scores are split by countback (more 🌟, then 🏮, ...). `scores` must
    be in posting order (storage returns them by message id); sorted() keeps
    that order for full ties, so whoever posted first is listed first.
    """
    if not scores:
        return "No results yet."

    ordered = sorted(scores, key=standing, reverse=True)
    places = day_places([standing(s) for s in ordered])
    lines = []
    for place, entry in zip(places, ordered, strict=True):
        lines.append(
            f"{place_label(place)} **{entry.score}** · {entry.member_name} · "
            f"{entry.emojis}"
        )
    return "\n".join(lines)


def best_results(
    all_scores: dict[int, list[MemberScore]],
) -> list[tuple[int, MemberScore]]:
    """Each member's best result ever as (puzzle_number, result), best first.

    Results are compared like in day_lines (score, then countback). If a member
    has equally good results on several days, the first of those days counts.
    Members who are fully tied are listed by who got there first.
    """
    best: dict[int, tuple[int, MemberScore]] = {}
    for puzzle_number in sorted(all_scores):
        for entry in all_scores[puzzle_number]:
            current = best.get(entry.member_id)
            if current is None or standing(entry) > standing(current[1]):
                best[entry.member_id] = (puzzle_number, entry)

    # Sort by day first; the second sort keeps that order for full ties.
    by_day = sorted(best.values(), key=lambda result: result[0])
    return sorted(by_day, key=lambda result: standing(result[1]), reverse=True)


def best_lines(all_scores: dict[int, list[MemberScore]]) -> str:
    """Everyone's best result ever and the day they got it, best first."""
    results = best_results(all_scores)
    if not results:
        return "No results stored yet."

    places = day_places([standing(entry) for _, entry in results])
    lines = []
    for place, (puzzle_number, entry) in zip(places, results, strict=True):
        lines.append(
            f"{place_label(place)} **{entry.score}** · {entry.member_name} · "
            f"{entry.emojis} · {day_text(puzzle_number)} (#{puzzle_number})"
        )
    return "\n".join(lines)


@dataclass
class MemberWins:
    member_name: str
    wins: Fraction = Fraction(0)
    # (puzzle_number, share of the win) for every puzzle this member won
    days: list[tuple[int, Fraction]] = field(default_factory=list)


def count_wins(all_scores: dict[int, list[MemberScore]]) -> dict[int, MemberWins]:
    """Wins per member, decided like day_lines (score, then countback).

    A puzzle shared by N fully tied winners gives each 1/N.
    """
    totals: dict[int, MemberWins] = {}
    for puzzle_number in sorted(all_scores):
        scores = all_scores[puzzle_number]
        if not scores:
            continue
        best = max(standing(s) for s in scores)
        winners = [s for s in scores if standing(s) == best]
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
