# PoE2 Merchant Ledger Enhanced: notes for LLMs

Windows desktop overlay for Path of Exile 2. It records which item is in which merchant tab (`Solo #`, `Guild #`) and labels
each Sales History row with the tab it came from. Python, PySide6, Windows OCR, one local JSON file.

Read this file first, then only the one you need:

| File | When |
|---|---|
| [agents/architecture.md](agents/architecture.md) | Changing code: modules, data flow, states, rules the code relies on |
| [agents/game.md](agents/game.md) | Anything about the screen, OCR, item text, sales list, or GGG's rules |
| [agents/testing.md](agents/testing.md) | Running, writing and speeding up tests, drawing the window, releasing |
| [agents/history.md](agents/history.md) | What was built and why, past bugs, known limits, open work |

`README.md` is the user guide. `docs/design/decisions-iteration-1.md` has every decision with its reason and wins over the
older specs and plan beside it.

## Never break these

1. **One reading per key press.** One screen capture per hotkey, one clipboard read per Ctrl+C, and that only with the mouse over an
   item. Clicks and timers read neither.
2. **No simulated input, no game memory, files, network traffic or hooks.** The app only looks.
3. **No network code.** Everything stays on the user's PC. No API, login, session cookie, telemetry or update check.
4. **Never guess a tab.** A wrong label is worse than `HOVER` or `UNKNOWN`. Unclear readings are refused with a message.
5. **Nothing covers the game's own elements**, and no window takes the keyboard from the game.
6. **The log has no item names, prices or copied text.** Pictures are never saved, except by `ledger.check`.
7. Default keys: never F5, F6 (user's wish), F9 (another tool quits the character with it) or F12 (Windows).

`tests/test_safety.py` enforces 1 to 3 with lists of allowed modules and Windows calls. If it fails, change your code. Extend a
list only if the owner agreed to the new ability.

## Commands

```bat
.venv\Scripts\python -m pytest -q -n 8
.venv\Scripts\ruff check .
.venv\Scripts\ruff format .
.venv\Scripts\python agents\draw_window.py
```

All tests (about 30 s) and both ruff commands must be clean before a commit.

## Working here

- **The game may be running.** Then never start the app, open windows, take screenshots, register hotkeys, touch the clipboard
  or send input. Tests are safe: they use Qt's `offscreen` platform. Ask the owner to try things in the game (`TODO.md`).
- **Test first.** Every bug fix starts with a test that fails for the right reason.
- **Simple first.** No new settings, layers or dependencies unless asked. Small functions, short docstrings that say why.
- **Plain words in the interface.** Messages say what to do next. If a text, key or page changes, change `README.md` and `TODO.md` too.
- **Branch `master`.** Short commit messages in plain English. Commit when the work is done; push, merge or open a pull request
  only when the owner asks for it.
- **This repository is public.** No personal data, real user names, local paths or secrets in files, pictures or commits.
