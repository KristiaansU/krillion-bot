"""Text for /krillion-help: (heading, body) sections shown as embed fields."""

from __future__ import annotations

HELP_SECTIONS: list[tuple[str, str]] = [
    (
        "/krillion",
        "Today's leaderboard, highest score first, with 🥇🥈🥉 for the top 3.",
    ),
    (
        "/krillion day:<day>",
        "Another day's leaderboard. `<day>` can be:\n"
        "• `143` or `#143`: puzzle number\n"
        "• `05.12.2026`, `05-12-2026` or `05/12/2026`: a date\n"
        "• `05.12`: a date this year\n"
        "• `yesterday`, `3 days ago`, `last week`",
    ),
    (
        "/wins",
        "Wins per player and which puzzles they won. "
        "Equal scores go to whoever has more 🌟, then 🏮, 🦑, 🐟, 🫧. "
        "Only identical results split the win, e.g. 1/2 each.",
    ),
    (
        "/best",
        "Everyone's best score ever and the day they got it. If they matched "
        "it later, the first day is shown.",
    ),
    (
        "/sync",
        "Re-reads the last 7 days of the channel and adds any results "
        "the bot missed (e.g. while it was offline). Once a day for the "
        "whole server.",
    ),
    (
        "/krillion-help",
        "This message. Only you can see it.",
    ),
    (
        "Posting your result",
        "Paste your Krillion result in the channel. Only your first post of "
        "the day counts, and only for that day's puzzle.\n"
        "✅ saved · ❌ not saved (you already have one today, or the score "
        "doesn't match the emojis) · ⏰ not today's puzzle",
    ),
    (
        "/krillion-remove player:@name day:<day> (admins)",
        "Deletes that player's result for the day (default today), e.g. if "
        "someone cheated. It stays removed: /sync and new posts for that day "
        "are ignored. Needs the Manage Server permission.",
    ),
]
