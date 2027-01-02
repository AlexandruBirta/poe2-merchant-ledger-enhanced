# Testing and releasing

## Setup

`install.bat` creates `.venv` with the pinned packages. Then:

```bat
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

Python 3.14 is recommended for users, 3.12 must keep working. Test both before a release.

## Tests

- `pytest -q -n 8` runs everything. While working, run one file, for example `pytest -q tests/test_matching.py`.
- `tests/conftest.py` sets Qt to `offscreen` and loads the reference pictures as fixtures. No window, hotkey or clipboard of the real
  desktop is touched.
- `tests/helpers.py` builds items, slots and tab readings. `World` in `test_app.py` is a game without a game: give it a picture, press
  keys, copy texts, move the clock. Prefer it for anything that crosses modules.
- A screenshot with the app's own frames hides the grid lines, so it is no use as a test picture. Crop player screenshots to the merchant
  panel, without character, league or realm.
- `tests/whole_run.py` runs the whole app in its own process for `test_safety.py` and reports everything it touched. A new ability shows
  up there.
- Stored items in tests need a real icon (`helpers.icon`), because icons are compared.
- Random players in `test_intake.py` and `test_app.py` cover the order of events. After a change in `intake.py`, `matching.py` or
  `recording.py`, also run a larger random simulation of your own and compare it with the code before your change.

## Looking at the window

`python agents/draw_window.py` draws every page with example data to `check-output/window-*.png`, without opening a window. Add a size from 80 to 150, or `small`
for the smallest size or `empty` for a new user. Look at the pictures after every change of the interface. For display scaling, set
`QT_SCALE_FACTOR=1.5` first. `docs/images/window.png` is the Home page drawn this way.

`python agents/draw_icon.py` draws `ledger/assets/app.ico`, the icon for shortcuts. Run it after changing the colours in `theme.py`.

## Traps

- `git` keeps all text files as LF and `.bat` files as CRLF (`.gitattributes`). Python scripts that edit files on Windows must
  pass `newline=""` or `newline="\n"`.
- In Git Bash, run a batch file as `cmd //c ".\\install.bat quiet"`.
- Style sheet pictures (`ledger/assets/*.png`) need a `@2x` version for scaled displays.
- Filling tables: fit the columns once after filling. Measuring after every cell takes seconds.
- A `QTableWidget` keeps its selection by row number. Clear it before refilling and select again by id.

## Packages

`requirements.in` -> `requirements.txt` with hashes: `pip-compile --generate-hashes --strip-extras requirements.in`. `install.bat` refuses packages without the
right hash.

```bat
.venv\Scripts\python -m pip freeze > check-output\freeze.txt
.venv\Scripts\python -m pip_audit -r check-output\freeze.txt --no-deps --disable-pip
```

Known and accepted on 1 January 2027: Pillow CVE-2026-137940 (fixed in 13.1.0), Qt CVE-2026-124650 and CVE-2026-124632 (fixed in 6.12.2).
No fixed version was on PyPI, and a test makes sure that the affected functions are not used. `pip-audit` does not know the Qt
ones, so also read https://www.qt.io/security-advisories. Update as soon as the fixed versions are out.

## Release

1. All tests on 3.14 and 3.12, both ruff commands, `pip-audit`.
2. Fresh copy from `git archive`, run `install.bat`, import `ledger.__main__`.
3. Raise `__version__` in `ledger/__init__.py`. It is shown in the window.
4. Renew `docs/images/` if the look changed. Example data only.
5. The owner goes through `TODO.md` in the real game.
