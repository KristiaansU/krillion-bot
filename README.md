# Krillion bot

Discord bot that silently collects Krillion results pasted in a channel and
answers `/krillion`, `/krillion summary` and `/sync`.

## Setup (once)

```bash
python3 -m venv .venv            # like a per-project node_modules for Python
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"          # -e = editable install, like `npm link`
pytest                           # run the tests
```

## Roadmap

| Step | What you build | New Python things |
|------|----------------|-------------------|
| 1 | `parser.py`: paste -> `KrillionResult` | dataclasses, `str` / unicode, `re`, exceptions, pytest |
| 2 | `puzzle_day.py`: puzzle number <-> day | `datetime`, `zoneinfo`, aware vs naive times |
| 3 | `storage.py`: SQLite, conflicting posts | `sqlite3`, context managers (`with`) |
| 4 | Dev Portal app, token, intents, shrimp avatar | (Discord setup) |
| 5 | `bot.py`: capture messages, `/sync` | `asyncio`, `async for`, discord.py events |
| 6 | `/krillion`, `/krillion summary`, cooldown, 1/N ties | app commands, `Fraction` |
| 7 | Deploy to Google Cloud e2-micro | systemd service |

Current step: [docs/step-1-parser.md](docs/step-1-parser.md)
