# Krillion bot

Discord bot that silently collects Krillion results pasted in a channel and
answers `/krillion` and `/sync`.

## Setup (once)

Needs [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync                          # creates .venv with the pinned Python and all dependencies
uv run pytest                    # run the tests
uv run ruff check .              # lint (style + common bugs)
uv run mypy                      # type-check src/
```

## Run

```bash
cp .env.example .env             # then fill in the token
uv run python -m krillion_bot
```

## Commands

- `/krillion`: today's leaderboard, highest score first, with medals and each
  player's emoji row.
- `/krillion day:<day>`: another day. `<day>` can be `143`, `05.12.2026`,
  `05-12-2026`, `05.12` (this year), `yesterday`, `3 days ago` or `last week`.
- `/wins`: wins per member and which puzzles. Equal scores are decided by countback (more 🌟, then 🏮, 🦑, 🐟, 🫧); only identical results split the win.
- `/sync`: re-read the last 7 days in every channel the bot can read; skips
  messages an earlier scan already read. Once per `SYNC_COOLDOWN_HOURS` (24).
- `/krillion-remove player:@name day:<day>` (Manage Server only): delete a
  result for good; later posts and syncs for that day are ignored.
- `/krillion-help`: how to use the bot (only the caller sees it).

New pastes are marked with a reaction: ✅ saved, ❌ not saved (the player
already has a result that day, it was removed by an admin, or the score
doesn't match the emojis), ⏰ not today's puzzle. Only each member's first post of the
day counts. The bot reads any channel it has access to, so give it #general
only. Set `DEBUG=true` to log every captured or skipped paste.

## Deploy

`deploy/krillion-bot.service` is a systemd unit for a Linux server. The server
needs uv; `deploy/update.sh` installs with `uv sync --locked --no-dev`.

