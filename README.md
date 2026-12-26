# Krillion bot

Discord bot that silently collects Krillion results pasted in a channel and
answers `/krillion` and `/sync`.

## Setup

### 1. Create the Discord bot

In the [Discord Developer Portal](https://discord.com/developers/applications),
create an application and open its **Bot** tab:

- Reset the token and keep it somewhere safe. It goes in `.env` later.
- Turn on **Message Content Intent**. Without it the bot can't read the pasted
  results. The other privileged intents can stay off.

Invite the bot with the `bot` and `applications.commands` scopes. It doesn't
need any server-wide permissions. Put your application ID in this link:

```
https://discord.com/oauth2/authorize?client_id=<APP_ID>&scope=bot+applications.commands&permissions=0
```

Then, in the channel where people post their results, allow the bot **View
Channel**, **Read Message History** and **Add Reactions**. The bot collects
from every channel it can see, so it's simplest to allow just that one.

### 2. Run it locally

You'll need [uv](https://docs.astral.sh/uv/getting-started/installation/). It
installs the right Python version (from `.python-version`) and the exact
dependencies from `uv.lock`, so there's no virtual environment to set up by hand.

```bash
git clone <repo-url>
cd krillion-bot
uv sync                          # creates .venv with Python and all dependencies
cp .env.example .env             # then paste in your bot token
uv run python -m krillion_bot
```

When the log says `Logged in as ...`, post a result in the channel and try
`/krillion`. The other settings in `.env` are optional and explained in
`.env.example`. To import results that were posted before the bot joined, set
`FULL_SCAN_ON_STARTUP=true` for one run. Results are stored in a local SQLite
file (`krillion.sqlite3` by default).

Only run one copy of the bot at a time, or both will answer the slash commands.

### Development

```bash
uv run pytest                    # tests
uv run ruff check .              # lint
uv run mypy                      # type-check src/
```

## Commands

- `/krillion`: today's leaderboard, highest score first, with medals and each
  player's emoji row.
- `/krillion day:<day>`: another day. `<day>` can be `143`, `05.12.2026`,
  `05-12-2026`, `05.12` (this year), `yesterday`, `3 days ago` or `last week`.
- `/wins`: wins per member and which puzzles. Equal scores are decided by countback (more 🌟, then 🏮, 🦑, 🐟, 🫧); only identical results split the win.
- `/best`: each member's best score ever and the day they got it, ranked like
  `/krillion`. If a member matched their best later, the first day is shown.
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

Any machine that can stay online works; the bot only makes outgoing
connections, so no ports need to be opened. A small Linux VM is plenty.

On the server, install uv, clone the repo, add a `.env`, and run
`uv sync --locked --no-dev`. That installs exactly what's in `uv.lock`, without
the test and lint tools. Then run `.venv/bin/python -m krillion_bot` under
whatever keeps it running.

The `deploy/` folder has what we use on a Debian VM, and you can adapt it:

- `krillion-bot.service` is a systemd unit. It runs the bot as a `krillion`
  user from `/home/krillion/krillion-bot` and restarts it if it crashes.
- `update.sh` pulls the latest code, copies it into that folder (keeping `.env`,
  `.venv` and the database), syncs dependencies and restarts the service.
  It runs `uv` through `sudo`, so install uv somewhere on the system path, such
  as `/usr/local/bin`, rather than in your home folder.
- `reset-db.sh` empties the database (keeping a backup); with `--rescan` the
  bot re-reads the whole channel history once.
