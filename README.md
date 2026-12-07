# Krillion bot

Discord bot that silently collects Krillion results pasted in a channel and
answers `/krillion`, `/krillion summary` and `/sync`.

## Setup (once)

```bash
python -m venv .venv             # a private Python + packages for this project
source .venv/Scripts/activate    # Git Bash on Windows (Linux/macOS: .venv/bin/activate)
pip install -e ".[dev]"          # -e = editable: code changes apply without reinstalling
pytest                           # run the tests
ruff check .                     # lint (style + common bugs)
mypy                             # type-check src/
```
