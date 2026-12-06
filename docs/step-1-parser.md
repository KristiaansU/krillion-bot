# Step 1: the result parser

Goal: make `pytest tests/test_parser.py` go green by implementing
`parse_result` in `src/krillion_bot/parser.py`. Don't change the tests.
(`tests/test_puzzle_day.py` is step 2, so it fails for now. That's expected.)

Run just this step's tests while you work:

```bash
pytest tests/test_parser.py -x      # -x = stop at first failure
```

## What the tests ask for

- A valid paste returns `KrillionResult(puzzle_number, score, emojis)`.
- Ordinary chat returns `None`.
- A message with a `Krillion #N` header that doesn't add up raises
  `InvalidResultError`. The bot will later log these in debug mode, so
  "not Krillion" and "broken Krillion" must be told apart.
- Tolerate: text before/after the paste, `\r\n`, spaces between emojis,
  and `⬛` followed by the invisible `️`.

## Python notes for a Java/TS developer

**`@dataclass(frozen=True)`** generates `__init__`, `__eq__` and `__repr__`,
like a Java `record`. That's why the test can compare with `==`.

**`str` is a sequence of Unicode code points**, not UTF-16 units like Java or
JS. So `list("🌟🦑")` is `["🌟", "🦑"]`, two items, no surrogate pairs.
Iterating a string gives you one emoji per item (as long as you strip
`️`, which is its own code point).

**`str | None` return type**: Python's `Optional`. Type hints aren't
enforced at runtime; they're for you and your editor.

**Exceptions instead of error codes**, same as Java. `InvalidResultError`
subclasses `ValueError`, so callers can catch either.

**Useful built-ins** (try them in a `python3` REPL first):
- `text.splitlines()`, `line.strip()`, `s.isdigit()`, `int(s)`
- `re.search(r"Krillion #(\d+)", text)` returns a match or `None`;
  `m.group(1)` is the number, `m.end()` is where the match stopped.
- `sum(EMOJI_SCORES[e] for e in emojis)`: a generator expression, like
  `emojis.stream().mapToInt(...).sum()`.
- `all(e in EMOJI_SCORES for e in emojis)`
- `tuple(...)` to turn a list into an immutable tuple for the dataclass.

## Suggested approach

1. Normalise: replace `\r\n` with `\n`, remove `️`.
2. Find the header with a regex. No match -> `return None`.
3. Take the lines after the header. The first one is the score.
4. The next non-blank line is the emoji line. Drop whitespace characters.
5. Validate count, known emojis, and sum; raise `InvalidResultError` with a
   message that says what's wrong (it will show up in debug logs).

Aim for about 25 lines. When it's green, send me the file and I'll review it
the way I would a merge request: correctness first, then Python style.
