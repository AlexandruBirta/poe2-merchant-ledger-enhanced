# PoE2 Merchant Ledger, Iteration 1: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local Windows app that records which item is in which PoE2 merchant tab and labels each Sales History row with the tab it came from.

**Architecture:** Pure readers turn a screenshot or copied text into plain data. Pure logic decides labels. A thin Windows layer supplies one capture per key press, PySide6 draws the overlay and window, and one JSON file holds the data.

**Tech Stack:** Python 3.12, PySide6, NumPy, Pillow, PyWinRT (Windows text recognition), pytest.

**Spec:** `docs/superpowers/specs/2027-01-01-iteration-1-design.md`

## Global Constraints

- Each key press causes exactly one screen or clipboard read. No timer or loop may read the screen or clipboard. Timers may read the mouse position and the foreground window's title only.
- No network code, memory access, injection, game file access, simulated input or keyboard/mouse hooks.
- A wrong label is worse than UNKNOWN or HOVER.
- Python 3.12. Exact versions and hashes pinned in `requirements.txt`. No database. No administrator rights. Runs from source; no `.exe`, no self-update.
- The app's own windows are never in its captures. They are made transparent for the capture, never excluded with `SetWindowDisplayAffinity`, so the user's own screenshots and recordings show them normally.
- The log never holds item names, prices or copied text.
- `README.md` and the window state: `This product isn't affiliated with or endorsed by Grinding Gear Games in any way.`
- Data in `%LOCALAPPDATA%\PoE2MerchantLedger\data.json`. Captures are never saved, except by the live check tool.
- Colours: GUILD purple `#7B2FBE`, SOLO green `#237A33`, HOVER and UNKNOWN amber `#8F5A0A`; current tab yellow `#F2C037`; white text. Dark panels `#16181D`, surfaces `#23262E`, text `#E8EAED`. Defaults the user can change: to record red `#E03131`, recorded green `#40C057`, each as border 3 px plus fill at 35% opacity.
- Target: 2560x1440 Windowed Fullscreen, Vulkan, HDR off, 100% Windows scaling. It must work there with no configuration.
- Reference coordinates are pixels of a 2560x1440 game window, origin top left. The screenshots were cropped by hand and may be up to 4 px smaller, without scaling.
- ChaosRecipeEnhancer is inspiration only. Copy no code from it (GPL v3).
- Default keys: F7 check, F8 record tab, F10 record all, F11 prices, F3 overlay. Never F1, F2, F5, F6, F9 or F12 as a default (F9 is `/exit` in Exiled Exchange 2).
- App elements never cover game text, buttons or icons, except red and green on item slots. Text contrast at least 4.5:1, size at least 13 px at reference scale.
- Commits stay local. Never push.

## Review Focus

- Unidentified item, or one with rune or enchant stats: it can be recorded, and its stats match its popup. Task 1.
- Price in an unexpected form (`~b/o 1/2 divine`, no note): the item is saved without a price and its sale shows HOVER. Task 1.
- Same item name and price sold many times in a row: no sale is counted twice or dropped silently. Task 8.
- Windows reports one Ctrl+C several times: it counts once, so it never confirms an identical item by itself. Task 13.
- A key is pressed while the app's own fills or price list are on screen: they are not read as part of the game. Tasks 11 and 13.

## Files

| File | Responsibility |
|---|---|
| `ledger/items.py` | Copied text to `Item`; text normalization |
| `ledger/ocr.py` | Image to text lines with positions |
| `ledger/history.py` | Sales list and hover popup readers |
| `ledger/tabs.py` | Selected tab and grid reader |
| `ledger/layout.py` | Calibration, coordinates, places of app elements |
| `ledger/store.py` | Data classes and the JSON file |
| `ledger/recording.py` | One tab: red items, ticks, copies |
| `ledger/flow.py` | Record current tab and Record all tabs, what is left |
| `ledger/intake.py` | Adding new sales without duplicates |
| `ledger/matching.py` | Label rules |
| `ledger/win.py`, `ledger/check.py` | Game window, capture, mouse, hotkeys; live check tool |
| `ledger/overlay.py` | Grid, ticks, tab bars, labels, messages |
| `ledger/bar.py` | Small dark, resizable bar with the five buttons |
| `ledger/theme.py` | Shared dark style for bar and windows |
| `ledger/prices.py` | Recorded prices list and sums |
| `ledger/settings.py` | Keys and look, stored in `settings.json` |
| `ledger/app.py` | Controller: keys, clicks and copies to actions |
| `ledger/window.py`, `ledger/tray.py`, `ledger/__main__.py` | Windows, tray icon, start, log |
| `tests/` | One test file per module; `tests/conftest.py` loads images from `docs/reference/` |

Reference images (all at scale 1.0): **A** `merchant-and-sales-history-2551x1438.png`, **B** `merchant-tab7-and-history-end.png`, **C** `sales-history-item-hover.png`, **D** `merchant-tab-item-hover.png`; **E** `merchant-solo7-renamed-tabs.png` (top part only), **F** `full-screen-solo7-new-order.png` (all panels open); text **T** `merchant-tab-item-copied.txt`. Fixtures `img_a` to `img_f` return Pillow RGB images, `text_t` returns a string, `ee2_items` returns the item texts of `exiled-exchange-2-item-samples.ts`, and `img_solo7` returns B with E's top 212 rows pasted over it.

---

### Task 1: Project setup and item parser

**Files:** Create `requirements.in`, `requirements.txt`, `requirements-dev.txt`, `.gitignore`, `pytest.ini`, `ledger/__init__.py`, `ledger/items.py`, `tests/conftest.py`, `tests/test_items.py`, `tests/test_safety.py`

**Interfaces:**
- Produces:
  - `Price(amount: Decimal, currency: str)`; currency is the display name, e.g. `"Chaos Orb"`
  - `Item(item_class: str, rarity: str, name: str, item_level: int | None, stats: tuple[str, ...], price: Price | None, raw: str)`
  - `parse_item(text: str) -> Item`, raising `ItemTextError`
  - `canonical(text: str) -> str`
  - `same_item(a: Item, b: Item) -> bool`; equal text apart from the `Note:` line
  - Dataclasses are frozen.

- [ ] **Step 1:** Run `git init`, create a virtual environment in `.venv`. List in `requirements.in`: PySide6, numpy, pillow, pytest, winrt-runtime, winrt-Windows.Media.Ocr, winrt-Windows.Graphics.Imaging, winrt-Windows.Storage.Streams, winrt-Windows.Globalization, winrt-Windows.Foundation and winrt-Windows.Foundation.Collections. Create `requirements.txt` with `pip-compile --generate-hashes` and install it with `pip install --require-hashes -r requirements.txt`. `requirements-dev.txt` holds pip-tools, ruff and pip-audit. Ignore `.venv` and `__pycache__`. Run `ruff check` before every commit in this plan.
- [ ] **Step 2: Write the failing tests**

```python
def test_rare_jewel(text_t):
    i = parse_item(text_t)
    assert (i.item_class, i.rarity, i.item_level) == ("Jewels", "Rare", 80)
    assert i.name == "Pandemonium Sliver Emerald"
    assert i.stats == ("12% increased Impale Magnitude",
                       "11% increased Magnitude of Poison you inflict",
                       "9% increased Life Recovery from Flasks",
                       "12% increased Charm Effect Duration")
    assert i.price == Price(Decimal(4), "Chaos Orb")

@pytest.mark.parametrize("note", ["~b/o 1/2 divine", "~price 4 chaos", "~b/o 4 mystery", ""])
def test_unknown_price_forms_give_no_price(text_t, note):
    assert parse_item(text_t.replace("~b/o 4 chaos", note)).price is None

@pytest.mark.parametrize("text", ["", "hello guild", "Item Class: Jewels"])
def test_not_an_item(text):
    with pytest.raises(ItemTextError):
        parse_item(text)

def test_modifiable_item_without_modifier_headings_is_refused(text_t):
    plain = "\n".join(l for l in text_t.splitlines() if not l.startswith("{"))
    with pytest.raises(ItemTextError, match="modifier"):
        parse_item(plain)

# ee2_items: every backtick text with "Item Class:" in docs/reference/exiled-exchange-2-item-samples.ts
def test_all_samples_are_accepted(ee2_items):
    assert len(ee2_items) == 31
    for text in ee2_items:
        i = parse_item(text)
        assert all(s and "(" not in s for s in i.stats)

def test_unidentified_item(ee2_items):
    i = parse_item(next(t for t in ee2_items if "Dunerunner Sandals" in t))
    assert (i.name, i.stats) == ("Dunerunner Sandals", ())

def test_rune_and_enchant_stats_without_heading(ee2_items):
    stats = {s for t in ee2_items for s in parse_item(t).stats}
    assert {"Bow Attacks fire an additional Arrow", "Allocates Cooked", "Legacy of Gold"} <= stats

def test_same_item_ignores_price_only(text_t):
    a = parse_item(text_t)
    assert same_item(a, parse_item(text_t.replace("4 chaos", "9 divine")))
    assert not same_item(a, parse_item(text_t.replace("12(8-12)% increased Impale", "11(8-12)% increased Impale")))

def test_canonical_absorbs_reader_mistakes():
    assert canonical("IOX Chaos Orb") == canonical("10x CHAOS ORB")
    assert canonical("Ventor's Gamble") == canonical("VENTOR\u2019S GAMBLE")
    assert canonical("12% Life") != canonical("13% Life")

def test_no_forbidden_imports():
    # walk ledger/*.py with ast; none may import these top-level names, or PySide6.QtNetwork / QtWebEngine*
    forbidden = {"socket", "http", "urllib", "requests", "httpx", "aiohttp", "ssl", "ftplib",
                 "pyautogui", "pynput", "keyboard", "mouse", "pymem", "subprocess"}

def test_no_forbidden_windows_functions():
    # none of these words occurs in ledger/*.py
    forbidden = {"SendInput", "keybd_event", "mouse_event", "SetCursorPos", "PostMessage", "SendMessage", "SetWindowsHookEx",
                 "OpenProcess", "ReadProcessMemory", "WriteProcessMemory", "CreateRemoteThread", "SetWindowDisplayAffinity"}
```

- [ ] **Step 3:** Run `pytest -v`. Expected: FAIL, `ledger.items` has no such names.
- [ ] **Step 4: Implement `ledger/items.py`.**
  - Sections split on `--------`. Name: the one or two lines after `Rarity:`, joined by a space.
  - Stats: every non-blank line following a `{ ... }` heading until the next heading or section, plus every line elsewhere that ends in one of the tags below (rune and enchant lines have no heading). Drop an option list written directly after a letter, as in `Legacy of Gold(...)`. Remove the range with `(\d+(?:\.\d+)?)\(-?\d+(?:\.\d+)?(?:-{1,2}\d+(?:\.\d+)?)?\)` to group 1, then any trailing `(implicit)`, `(enchant)`, `(rune)`, `(added rune)`, `(crafted)`, `(desecrated)`, `(fractured)` and ` — Unscalable Value`.
  - Price: only `Note: ~b/o <number> <id>`, with ids `chaos`, `exalted`, `divine`. Others give `None`.
  - Magic, Rare and Unique items with no headings and no line `Unidentified` raise `ItemTextError` mentioning "modifier".
  - `canonical`: uppercase; `I`, `L`, `|` to `1`; `O` to `0`; then drop everything except `A-Z0-9%+.-`.
- [ ] **Step 5:** Run `pytest -v`. Expected: PASS.
- [ ] **Step 6:** `git add` the files above plus `docs`, and the original plan; commit `"add project setup and item parser"`.

### Task 2: Text recognition and sales list reader

**Files:** Create `ledger/ocr.py`, `ledger/history.py`, `tests/test_history.py`

**Interfaces:**
- Consumes: `Price`, `canonical`
- Produces:
  - `Line(text: str, x: int, y: int, right: int, bottom: int)` in input-image pixels
  - `read_lines(image: Image, zoom: int = 2) -> list[Line]`, sorted by y then x
  - `Row(name: str, maybe_cut: bool, price: Price | None, y: int, price_y: int, name_right: int)`
  - `HistoryPage(rows: tuple[Row, ...], filtered: bool, at_top: bool, at_end: bool, offset: float)`; offset is the estimated number of rows above the first one
  - `read_history(window: Image) -> HistoryPage`, raising `ReadError(message)`

- [ ] **Step 1: Write the failing tests**

```python
NAMES_A = ["Cremating Amethyst Ring of the Bear", "Flaring Amethyst Ring of the Tempest", "Ventor's Gamble Gold Ring",
  "Armageddon Bliss Sapphire", "Glyph Scar Sapphire", "Surefooted Sigil Jade Amulet", "Greymake Brimmed Helm",
  "Infernal Chiming Staff of Vanquishing", "Bramble Shard Emerald", "Chernobog's Pillar Blacksteel Tower Shie",
  "Hypnotic Star Emerald"]
PRICES_A = [(3,"Chaos Orb"),(1,"Divine Orb"),(5,"Exalted Orb"),(17,"Divine Orb"),(10,"Chaos Orb"),(1,"Chaos Orb"),
  (5,"Chaos Orb"),(6,"Exalted Orb"),(5,"Divine Orb"),(4,"Chaos Orb"),(10,"Chaos Orb")]
NAMES_B = ["Bolting Ruby Ring of the Narwhal", "Rotund Amber Amulet of the Despot", "Consistent Primed Quiver of Ease",
  "Heavy Belt", "Cheetah's Tasalian Greaves of Titanium S", "Blueflame Bracers Goldcast Cuffs",
  "Overpowering Storm Dagger of the Cha", "Blackheart Iron Ring", "Stout Gold Amulet of Havoc",
  "Prospero's Coin - Polish That Gear", "Slivertongue Zealot Bow"]
PRICES_B = [(15,"Exalted Orb"),(1,"Chaos Orb"),(5,"Exalted Orb"),(32,"Exalted Orb"),(5,"Exalted Orb"),(2,"Exalted Orb"),
  (2,"Exalted Orb"),(3,"Exalted Orb"),(2,"Exalted Orb"),(1,"Chaos Orb"),(1,"Chaos Orb")]

# parametrized over A and B:
#   [canonical(r.name) for r in rows] == [canonical(n) for n in names]   (the cut 12th row of A is absent)
#   [(r.price.amount, r.price.currency) for r in rows] == prices
#   filtered is False
#   F gives the same rows as A
#   A: at_top True, at_end False, offset within 1 of 0;  B: at_top False, at_end True, offset between 80 and 105

def test_short_list_without_scrollbar(img_a):  # paint the bar column (1546,88)-(1560,1149) black: at_top and at_end are both True

def test_cut_names(img_a, img_b):       # maybe_cut is True for row 10 of A and rows 5 and 7 of B; False for "Heavy Belt"
def test_scrolled_mid_row(img_a):       # shift the list area (903,80)-(1523,1155) up 50 px: rows equal NAMES_A[1:]
def test_popup_over_list_is_refused(img_a):  # paint a 700x560 black box at (900,300): ReadError, "Move the mouse off the list"
def test_search_text_marks_filtered(img_a):  # paint out "Search here" at (1115,1166)-(1390,1194): filtered is True
def test_no_history_panel():            # black 2551x1438 image: ReadError, "Open Sales History first"
```

- [ ] **Step 2:** Run `pytest tests/test_history.py -v`. Expected: FAIL, module missing.
- [ ] **Step 3: Implement `read_lines`** with `OcrEngine`, using an `en` language, on the image enlarged by `zoom` (bicubic). Divide positions by `zoom`. If English recognition is missing, raise `ReadError("Install the English language pack in Windows Settings")`.
- [ ] **Step 4: Implement `read_history`.**
  - Read area (903,80)-(1523,1155). Anchor rows on `SOLD:` and `FOR:` lines; a row needs both. Name and price text start at x 1004, on the anchor's line within 12 px.
  - Adjacent rows must be 94 ± 5 px apart, otherwise raise the "Move the mouse off the list" error.
  - Amount: leading `[0-9IlL|Oo]+` before `x`, mapped as in `canonical`. Currency: the known display name found in the rest of the line, otherwise the cleaned text itself. An unreadable amount gives `price=None`.
  - `maybe_cut`: name's right edge is at x 1465 or more.
  - Scrollbar: column x 1548, track y 88-1148. Handle pixels have R+G+B above 150 (measured about 320, track at most 30). `at_top`: handle starts within 6 px of the track's start; `at_end`: ends within 6 px of its end. Total rows = 11.4 x track length / handle length; offset = handle position / free track x (total - 11.4). No handle means the whole list is visible.
  - `filtered`: the search box area does not read `Search here`.
- [ ] **Step 5:** Run the tests. Expected: PASS. **Step 6:** Commit `"add sales list reader"`.

### Task 3: Hover popup reader

**Files:** Modify `ledger/history.py`; create `tests/test_popup.py`

**Interfaces:**
- Consumes: `read_lines`, `Row`, `Item`, `canonical`
- Produces:
  - `Popup(name: str, lines: tuple[str, ...], stat_lines: tuple[str, ...])`
  - `read_popup(window: Image, name: str, maybe_cut: bool) -> Popup | None`
  - `stats_agree(stats: tuple[str, ...], popup: Popup) -> bool`

- [ ] **Step 1: Write the failing tests**

```python
SHIELD = ("135% increased Armour", "Gain 1% of Damage as Fire Damage per 1% Chance to Block",
          "+37% to Fire Resistance", "+25% to Chaos Resistance", "+160 to Stun Threshold")

def test_shield(img_c):
    p = read_popup(img_c, "Chernobog's Pillar Blacksteel Tower Shie", True)
    assert canonical(p.name) == canonical("Chernobog's Pillar Blacksteel Tower Shield")
    assert stats_agree(SHIELD, p)
    assert stats_agree(SHIELD[::-1], p)                          # order does not matter
    assert not stats_agree(("136% increased Armour",) + SHIELD[1:], p)
    assert not stats_agree(SHIELD[:4], p)                        # popup has a stat the item lacks
    assert not stats_agree(SHIELD + ("+5 to Strength",), p)      # item has a stat the popup lacks

def test_copied_jewel_matches_its_popup(img_d, text_t):
    i = parse_item(text_t)
    assert stats_agree(i.stats, read_popup(img_d, i.name, False))

def test_number_boundaries():
    p = Popup("X", ("112% increased Armour",), ("112% increased Armour",))
    assert not stats_agree(("12% increased Armour",), p)

def test_no_popup(img_a):
    assert read_popup(img_a, "Chernobog's Pillar Blacksteel Tower Shie", True) is None
```

- [ ] **Step 2:** Run the tests. Expected: FAIL, `read_popup` missing.
- [ ] **Step 3: Implement.**
  - Filter: pixel black if its highest channel is 135 or more, otherwise white. Then `read_lines` at zoom 2.
  - Header: one line, or two consecutive lines, whose joined canonical text equals the name, or starts with it when `maybe_cut`, and whose left edge is not the list's name column (x 1004 ± 20 in a full window). Keep only lines below it whose centre is within 12 px of the header's centre.
  - `stat_lines`: kept lines whose bright pixels are blue on average (B > 200, R < 170), with at least 4 letters, not starting with `Grants Skill`.
  - `stats_agree`, on canonical text with line breaks removed: each stat occurs in the joined popup lines and is not preceded by a digit, **and** each stat line occurs in the joined stats. This handles long stats wrapped over two lines.
- [ ] **Step 4:** Run the tests. Expected: PASS. **Step 5:** Commit `"add hover popup reader"`.

### Task 4: Tab reader

**Files:** Create `ledger/tabs.py`, `ledger/assets/empty_slot.png` (70x70 crop of B at (373,706)), `tests/test_tabs.py`

**Interfaces:**
- Consumes: `read_lines`, `ReadError`
- Produces:
  - `GridItem(col: int, row: int, w: int, h: int, icon: bytes)`; zero-based; icon is a 32x32 RGB PNG
  - `StripTab(name: str, group: str, x: int, right: int, selected: bool)`; name is `"Solo 7"`, group `"SOLO"` or `"GUILD"`
  - `TabReading(name: str, group: str, items: tuple[GridItem, ...], strip: tuple[StripTab, ...])`
  - `parse_tab_name(text: str, colour: str) -> tuple[str, str] | None`; gives name and group
  - `read_strip(window: Image) -> tuple[StripTab, ...]`, `read_grid(window: Image) -> tuple[GridItem, ...]`, `read_tab(window: Image) -> TabReading`; all raise `ReadError`
  - `icon_difference(a: bytes, b: bytes) -> float`, `cell_at(x: int, y: int) -> tuple[int, int] | None`, `SAME_ICON = 6.0`

- [ ] **Step 1: Write the failing tests**

```python
def test_strip_names(img_e):
    t = read_strip(img_e)
    assert [x.name for x in t] == ["Solo 5", "Solo 6", "Solo 7", "Guild 1", "Guild 2", "Guild 3"]
    assert [x.group for x in t] == ["SOLO"] * 3 + ["GUILD"] * 3
    assert [x.selected for x in t] == [False, False, True, False, False, False]

@pytest.mark.parametrize("text,colour,expected", [
    ("Solo 7", "green", ("Solo 7", "SOLO")), ("Guildl", "purple", ("Guild 1", "GUILD")),
    ("SOLO IO", "green", ("Solo 10", "SOLO")), ("Guild 3", "green", None), ("Solo", "green", None),
    ("7", "green", None), ("Dump 2", "purple", None)])
def test_parse_tab_name(text, colour, expected): ...

def test_new_order(img_f):       # cut-off "lo 1" on the left is ignored
    t = read_strip(img_f)
    assert [x.name for x in t] == ["Solo 2", "Solo 3", "Solo 4", "Solo 5", "Solo 6", "Solo 7"]
    assert [x.selected for x in t] == [False] * 5 + [True]

def test_guild_before_solo():    # Guild 2, Guild 3, Solo 1, Solo 2 is a valid order
def test_order_is_checked():     # names Solo 5, Solo 8, Solo 7 or a repeat: ReadError, "Could not read the tab names"
def test_old_names_are_refused(img_b):  # selected tab "7": ReadError, "Rename this tab to Solo # or Guild #"

def test_full_screen(img_f):
    t = read_tab(img_f)
    assert (t.name, t.group, len(t.items)) == ("Solo 7", "SOLO", 50)

def test_full_reading(img_solo7):
    t = read_tab(img_solo7)
    assert (t.name, t.group, len(t.items)) == ("Solo 7", "SOLO", 50)

def test_guild3_grid(img_a):
    items = read_grid(img_a)
    assert len(items) == 28 and sum(i.w * i.h for i in items) == 61
    assert {(i.col, i.row) for i in items if (i.w, i.h) == (2, 2)} == {
        (0,8),(2,8),(4,8),(6,8),(8,8),(0,10),(2,10),(4,10),(6,10),(8,10),(10,10)}

def test_solo7_grid(img_b):
    items = read_grid(img_b)
    assert len(items) == 50 and all((i.w, i.h) == (1, 1) for i in items)
    assert (8, 0) not in {(i.col, i.row) for i in items}

def test_icons(img_b):       # slots (0,2) and (1,2), both diamonds: <= SAME_ICON; (0,2) against coin (11,2): > SAME_ICON
def test_cell_at():          # (23,216)->(0,0); (862,1055)->(11,11); (10,300)->None
def test_covered_grid(img_a):  # black 400x400 box at (200,500): ReadError, "Move the mouse off the grid"
def test_no_merchant():        # black image: ReadError, "Open your merchant tab first"
```

- [ ] **Step 2:** Run the tests. Expected: FAIL, module missing.
- [ ] **Step 3: Implement.**
  - Grid origin (23,216), pitch 70, 12x12. Border at x 20 ± 3: purple about (101,0,73), green about (87,114,0). It gives the colour. All four sides must be unbroken for 95% of their length.
  - Empty slot: mean absolute channel difference from `empty_slot.png` over the inner 58x58 px, best of shifts up to ± 2 px, below 7. A slot that is neither empty nor has a blue or item-like background (for example flat black) means the grid is covered.
  - Item border between two occupied slots: for each offset from -3 to 3 px, the share of 64 positions where the line is more than 6 brighter (R+G+B) than the pixels 3 px away on both sides. Best share of 85% or more is a border. Join slots without borders; a non-rectangular group means the grid is covered.
  - Strip: y 178-208, from x 57 to the first non-tab pixel run (the `+` button moves, so never assume its position). Tabs are runs of green (about 50,66,0 at the top, 56,75,0 lower) or purple (about 66,0,47) fill in rows 182, 186 or 202. Bridge gaps up to 9 px, because tall letters interrupt the fill (tested); gaps between tabs are about 16 px. Ignore runs under 30 px. Selected: at least 15% brighter than that colour's unselected fill; none or several is `ReadError("Could not see which tab is open")`.
  - Names: crop each tab, zoom 4, 40 px black margin, `read_lines`. Reading the whole strip at once fails (tested); single tabs gave 12 of 12 on E and F. Letter case varies, so ignore it. `parse_tab_name` accepts `Solo` or `Guild` plus digits, maps `I`, `l` to 1 and `O` to 0 in the number only.
  - A tab cut off at either end is dropped if its name cannot be parsed. An unreadable tab in the middle is an error. Within each group numbers must rise left to right.
- [ ] **Step 4:** Run the tests. Expected: PASS. If a threshold fails, measure and adjust the constant only while same and different stay clearly apart; otherwise stop and report.
- [ ] **Step 5:** Commit `"add merchant tab reader"`.

### Task 5: Data file

**Files:** Create `ledger/store.py`, `tests/test_store.py`

**Interfaces:**
- Consumes: `Item`, `Price`, `parse_item`
- Produces (mutable dataclasses):
  - `Tab(id: int, name: str, group: str, checked_at: datetime | None, complete: bool, skipped: bool)`; group is `"GUILD"` or `"SOLO"`; name is unique
  - `StoredItem(id: int, tab_id: int, tab_name: str, group: str, col: int, row: int, w: int, h: int, icon: bytes, item: Item | None, recorded_at: datetime | None, last_seen: datetime, gone_at: datetime | None, state: str)`; state is `present`, `gone` (assumed sold), `sold` (confirmed) or `not_sold`; `item` is `None` while its border is red
  - `Sale(id: int, name: str, maybe_cut: bool, price: Price, baseline: bool, gap_below: bool, first_seen: datetime, label: str, group: str | None, item_id: int | None, reason: str, confirmed: bool, final: bool)`
  - `Round(mode: str, started_at: datetime)`; mode is `"current"` or `"all"`
  - `Data(tabs: list[Tab], items: list[StoredItem], sales: list[Sale], round: Round | None)`; sales newest first
  - `Store(path: Path)` with attribute `data: Data`, `save() -> None`, `next_id() -> int`, `archive(now: datetime) -> Path`

- [ ] **Step 1: Write the failing tests**

```python
def test_round_trip(tmp_path): ...           # a tab, a copied item, a red item and a sale are equal after reopening
def test_missing_file_starts_empty(tmp_path): ...
def test_interrupted_save_keeps_old_data(tmp_path, monkeypatch): ...  # os.replace raises: reopening gives the old data
def test_damaged_file_uses_backup(tmp_path): ...  # data.json truncated: data.json.bak is loaded
def test_both_damaged_is_an_error(tmp_path): ...  # StoreError, files left untouched
def test_archive_starts_fresh(tmp_path): ...      # new league: old file renamed with the date, data empty
```

- [ ] **Step 2:** Run `pytest tests/test_store.py -v`. Expected: FAIL, module missing.
- [ ] **Step 3: Implement.** JSON with `"version": 1`; bytes as base64, amounts as strings, times as ISO text. Store each item's `raw` text and rebuild `Item` with `parse_item`. Save: write `data.json.tmp`, flush and `os.fsync`, copy the current file to `data.json.bak`, then `os.replace`.
- [ ] **Step 4:** Run the tests. Expected: PASS. **Step 5:** Commit `"add data file"`.

### Task 6: Recording

**Files:** Create `ledger/recording.py`, `tests/test_recording.py`

**Interfaces:**
- Consumes: `TabReading`, `GridItem`, `icon_difference`, `Item`, `Store`
- Produces:
  - `SoldSlot(place: GridItem, text: str)`; text is the recorded price, e.g. `"10 chaos"`, or `"no price"`
  - `Outcome(message: str, red: tuple[GridItem, ...] = (), green: tuple[GridItem, ...] = (), sold: tuple[SoldSlot, ...] = (), complete: bool = False, tab_id: int | None = None)`
  - `Recorder(store: Store)` with `press(reading: TabReading, now: datetime) -> Outcome`, `copy(item: Item, cell: tuple[int, int] | None, steady: bool) -> Outcome`, `pause() -> Outcome`, and property `active: bool`

- [ ] **Step 1: Write the failing tests** with hand-made `TabReading`s:

```python
def test_new_tab_is_created_without_questions(): ...    # "Guild 3": group GUILD, all items red
def test_known_tab_is_found_by_name(): ...
# full recording (Data.round is set)
def test_every_item_turns_red_again(): ...              # also items recorded before
def test_copy_turns_one_item_green(): ...               # "Guild 3: 1 of 28", saved at once
def test_complete_only_when_all_green(): ...            # 27 of 28: complete False, tab.complete False; 28: both True
def test_pressing_again_continues(): ...                # green ones of this round stay green
def test_restart_continues(): ...                       # new Recorder on the reopened store: same red and green
def test_old_data_kept_until_copied(): ...
def test_same_item_new_price_is_updated(): ...          # no assumed sale
def test_lookalike_swap_is_found(): ...                 # same icon, other text: old one gone, new one stored
def test_two_items_trading_places_is_no_sale(): ...     # A and B swap slots: both present, none gone
# quick check (no round)
def test_quick_check_reds_only_new_items(): ...
def test_quick_check_marks_empty_slots(): ...           # SoldSlot at the old place with "10 chaos"
def test_quick_check_keeps_marks_when_repeated(): ...   # marks stay until that place is recorded again; no new assumed sales
# both
def test_recorded_exactly_once(): ...                   # same place copied twice: one entry, count unchanged
def test_moving_mouse_is_refused(): ...                 # steady=False: stays red, "Hold the mouse still"
def test_identical_text_needs_second_press(): ...       # compared with green items only: refused once, accepted when repeated there
def test_identical_confirmation_is_per_place(): ...     # refused at place 2, then place 3: refused again
def test_red_and_green_cover_every_item(): ...          # no overlap; together all items of the tab
def test_any_cell_of_a_big_item(): ...                  # cell (1,1) of a 2x2 item at (0,0)
def test_copy_refused(): ...       # not active, empty cell, and "Rings" on a 2x2 item: message, nothing saved
def test_pause_refuses_copies(): ...                    # message contains "press the key again"
def test_missing_item_is_assumed_sold(): ...            # state gone, price, tab and stats kept, last_seen and gone_at set
def test_message_reports_assumed_sales(): ...           # "Guild 3: 2 items gone, assumed sold"
def test_vanished_unrecorded_items_are_counted(): ...   # "1 item without details also gone", nothing stored for it
def test_replaced_item(): ...                           # different icon: old one gone, new one red
def test_sold_item_place_turns_red(): ...               # state sold but the same icon is there: new red item
def test_moved_item_is_not_kept_twice(): ...            # same_item recorded elsewhere, before or after the gap is seen: no assumed sale
```

- [ ] **Step 2:** Run the tests. Expected: FAIL, module missing.
- [ ] **Step 3: Implement.**
  - A tab is identified by its name alone.
  - Same item: same column, row and size, and `icon_difference` at most `SAME_ICON`.
  - Green means: has details and, during a round, `recorded_at >= round.started_at`.
  - Never-recorded items that disappear are deleted and counted.
  - Each item recorded at a place where a different or no item was stored cancels one `gone` item that is `same_item`, in either order.
  - Size check only for `Rings`, `Amulets`, `Jewels` (1x1), `Belts` (2x1), `Helmets`, `Gloves`, `Boots` (2x2), `Body Armours` (2x3).
- [ ] **Step 4:** Run the tests. Expected: PASS. **Step 5:** Commit `"add tab recording"`.

### Task 7: Recording flows

**Files:** Create `ledger/flow.py`, `tests/test_flow.py`

**Interfaces:**
- Consumes: `Recorder`, `Outcome`, `TabReading`, `StripTab`, `Store`
- Produces:
  - `TabBar(x: int, right: int, state: str)`; state is `todo`, `current` or `done`
  - `View(message: str, red: tuple[GridItem, ...] = (), green: tuple[GridItem, ...] = (), sold: tuple[SoldSlot, ...] = (), bars: tuple[TabBar, ...] = (), left: tuple[str, ...] = (), running: bool = True)`
  - `Flow(recorder: Recorder, store: Store)` with `mode: str | None` (`None` without a round), `record(mode: str, reading: TabReading, now: datetime) -> View` (starts or continues), `check(reading: TabReading, now: datetime) -> View`, `stop() -> View`, `copy(item: Item, cell: tuple[int, int] | None, steady: bool) -> View`, `leave_grid() -> View`, `skip(name: str) -> None`

- [ ] **Step 1: Write the failing tests** with a hand-made strip `Solo 2, Solo 3, Guild 1`:

```python
def test_current_ends_after_last_item(): ...    # running False, mode None, every item green, no bars
def test_check_is_quick_check(): ...            # no bars, mode stays None
def test_check_leaves_running_round_alone(): ... # message names the key, red and green unchanged
def test_record_again_continues(): ...          # same tab, round unfinished: green items stay
def test_record_after_completion_starts_fresh(): ... # everything red
def test_current_on_another_tab_starts_there(): ... # first tab stays incomplete, its data is kept
def test_switching_mode_keeps_green_items(): ...
def test_stop(): ...                            # mode None, nothing recorded is lost
def test_bars(): ...                            # first press: selected tab current, others todo
def test_completed_tab_turns_done(): ...        # still running, left no longer holds it
def test_recorded_tab_is_todo_in_a_new_round(): ...
def test_empty_tab_is_done_at_once(): ...
def test_hidden_tabs_are_known_from_numbers(): ...  # Solo 1 is in left although never seen
def test_higher_tab_is_added_when_seen(): ...   # a later strip shows Guild 2: it joins left
def test_ends_when_nothing_is_left(): ...       # running False, "All 4 tabs recorded"
def test_skipped_tab_is_not_expected(): ...
def test_leaving_unfinished_tab_keeps_it_todo(): ...   # its green items are kept
def test_leave_grid_keeps_bars(): ...           # red and green empty, bars unchanged, copies refused
def test_round_survives_restart(): ...
```

- [ ] **Step 2:** Run `pytest tests/test_flow.py -v`. Expected: FAIL, module missing.
- [ ] **Step 3: Implement.** Expected tabs: for each group, 1 to the highest number in the store or strip, without skipped ones. A tab is done when it was read in this round, is complete and has no item older than the round. Everything is derived from the store, so a restart changes nothing.
- [ ] **Step 4:** Run the tests. Expected: PASS. **Step 5:** Commit `"add recording flows"`.

### Task 8: Reading the whole sales list without duplicates

**Files:** Create `ledger/intake.py`, `tests/test_intake.py`

**Interfaces:**
- Consumes: `HistoryPage`, `Row`, `Store`, `canonical`
- Produces:
  - `IntakeResult(sale_ids: tuple[int | None, ...], status: str, message: str, new_count: int)`; one id per row; status is `more`, `reached`, `end`, `skipped`, `not_top`, `ambiguous` or `filtered`
  - `Intake(store: Store)` with `add(page: HistoryPage, now: datetime) -> IntakeResult` and `start_again(now: datetime) -> None`

- [ ] **Step 1: Write the failing tests.** Rows are numbers, 1 is the oldest sale; a helper cuts an 11-row page out of a list and sets `at_top`, `at_end` and `offset`:

```python
def test_first_check_is_baseline(): ...          # every row of the first check, and all older ones, baseline True
def test_same_page_twice_adds_nothing(): ...
def test_few_new_sales(): ...                    # 2 new on top -> reached, new_count 2, baseline False
def test_sixty_new_sales_page_by_page(): ...     # 100 rows, 40 known: pages at offset 0, 8, 16 ... -> more, then reached;
                                                 # all 60 stored once, newest first
def test_every_page_is_saved_at_once(): ...      # stop after 2 pages, reopen the store: 19 rows kept, gap_below on the last
def test_gap_is_filled_at_next_check(): ...      # later: 3 newer sales, scroll down -> gap closed, no duplicates, right order
def test_two_gaps(): ...                         # two unfinished checks in a row, then one complete: all in order
def test_end_of_list_closes_gap(): ...           # known sales are no longer listed -> end, gap_below False
def test_scrolling_past_known_sales_adds_older(): ...
def test_overlap_below_three_is_skipped(): ...   # 2 common rows -> skipped, nothing saved
def test_start_below_top(): ...                  # unknown rows, not at_top -> not_top, nothing saved
def test_known_rows_below_top_are_still_labelled(): ...  # sale_ids filled, nothing added
def test_scrolling_back_up_is_fine(): ...
def test_identical_sales_use_scrollbar(): ...    # 30 equal rows, page at offset 8 after offset 0 -> 8 added
def test_identical_sales_without_certainty(): ... # two placements fit within 2 rows of the offset -> ambiguous, nothing saved
def test_sales_arriving_while_scrolling(): ...   # one new sale shifts the list between two pages -> still joins by content
def test_filtered_page_saves_nothing(): ...
def test_unreadable_price_is_not_saved(): ...    # price None -> ambiguous, message names the row
def test_start_again(): ...                      # the next check is a new baseline; old sales are kept
```

- [ ] **Step 2:** Run the tests. Expected: FAIL, module missing.
- [ ] **Step 3: Implement.** A row's key is its canonical name and price. Stored sales form unbroken stretches separated by `gap_below`.
  - Placement: every position of the page against each stretch where all overlapping rows agree and the overlap is at least 3, or the whole stretch or page if shorter. Exactly one: accept. Several: keep those within 2 rows of `offset`, counted from the top of the current check; accept if one is left, otherwise `ambiguous`.
  - A page that fits no stretch starts a new one on top only if `at_top`; if not, `skipped` during a check and `not_top` at its start.
  - A page touching two stretches joins them and clears the gap. `at_end` clears the gap below the last row read.
  - Rows older than a baseline row are baseline.
  - Each accepted page is saved in one `store.save()`.
- [ ] **Step 4:** Run the tests. Expected: PASS. **Step 5:** Commit `"add complete sales list intake"`.

### Task 9: Matching

**Files:** Create `ledger/matching.py`, `tests/test_matching.py`

**Interfaces:**
- Consumes: `StoredItem`, `Sale`, `Popup`, `stats_agree`, `canonical`
- Produces:
  - `Result(label: str, group: str | None, item_id: int | None, reason: str, confirmed: bool = False)`
  - `match_sales(sales: list[Sale], items: list[StoredItem]) -> dict[int, Result]` for sales that are not `final`
  - `match_popup(sale: Sale, popup: Popup, items: list[StoredItem]) -> Result`; `items` includes the one currently tied to this sale
  - `apply(store: Store, results: dict[int, Result]) -> None`; ties items to sales, sets `sold`, and returns a previously tied item to `gone`
  - `finish_check(store: Store, started_at: datetime, reached: bool) -> None`; called on status `reached` or `end`, marks every sale with a tab label as `final`. If `reached`, items `gone` before `started_at` with no sale and no open HOVER row of their name become `not_sold`. A hover can still correct a final sale

- [ ] **Step 1: Write the failing tests** (G1 and G3 are guild tabs, `5` is a solo tab):

| Test | Given | Expected label |
|---|---|---|
| `test_name_and_price` | one in G3, same price | `Guild 3`, group GUILD |
| `test_gone_item_still_matches` | as above, state gone | `Guild 3` |
| `test_twins_in_one_tab` | two in G3, same price, one sale | `Guild 3` |
| `test_two_sales_two_twins` | two in G3, two sales | both `Guild 3`, different `item_id` |
| `test_more_sales_than_items` | one in G3, two sales | both `HOVER` |
| `test_twins_in_different_tabs` | G3 and 5, same price | `HOVER` |
| `test_twins_with_different_prices` | G3 5 exalted, 5 1 divine, sold for 1 divine | `5` |
| `test_other_price` | listed 4 chaos, sold 5 chaos | `HOVER` |
| `test_no_listing_price` | item without price | `HOVER` |
| `test_twin_without_price_blocks` | G3 same price, 5 without price | `HOVER` |
| `test_never_recorded` | no candidate | `UNKNOWN` |
| `test_sold_item_is_not_reused` | only candidate is sold | `UNKNOWN` |
| `test_baseline_with_candidate` | one in G3, same price, sale is baseline | `HOVER` |
| `test_baseline_without_candidate` | never recorded, baseline | `UNKNOWN` |
| `test_older_row_changes_count` | one in G3 labelled, then a second equal sale is added | both `HOVER`, the item is free again |
| `test_cut_name` | `Chernobog's Pillar Blacksteel Tower Shie`, item `...Shield` | `Guild 3` |
| `test_popup_one` | one agrees | its tab, `confirmed` |
| `test_popup_two_same_tab` | two agree in G3 | `Guild 3`, `confirmed` |
| `test_popup_same_group` | G1 and G3 agree | `GUILD` |
| `test_popup_both_groups` | G3 and 5 agree | `UNKNOWN` |
| `test_popup_none` | none agrees | `UNKNOWN` |
| `test_popup_unidentified` | same unidentified item in G3 and 5, popup without stats | `UNKNOWN` |
| `test_popup_baseline` | baseline sale, one agrees | its tab, `confirmed` |
| `test_popup_corrects_label` | labelled `Guild 3`, popup agrees with item in 5 | `5`; the G3 item is free again |

  Each test also asserts that `reason` is not empty.

  Tests for `apply`, and the whole cycle:

```python
def test_paired_item_leaves_its_tab(): ...      # state sold; sale keeps label, group and price
def test_hover_or_unknown_changes_no_item(): ...
def test_final_label_ignores_later_twin(): ...  # Guild 3 sale final; twin recorded and sold in Solo 5 later: old label stays, new one Solo 5
def test_item_recorded_after_the_sale_was_seen_is_no_candidate(): ...
def test_hover_rows_stay_open_after_finish(): ...
def test_assumed_sale_is_confirmed_by_history(): ...     # one entry, state sold, sale price from history
def test_complete_check_clears_item_taken_out(): ...     # status reached, no sale of that name: not_sold
def test_end_of_list_keeps_it_assumed(): ...             # status end: still gone
def test_check_before_it_went_missing_proves_nothing(): ... # gone_at later than the check's start: still gone
def test_open_hover_row_keeps_it_assumed(): ...
def test_not_sold_item_is_no_candidate(): ...
def test_wrong_pairing_is_released(): ...       # old item gone, right item sold
def test_record_sell_check(tmp_path): ...       # record 2 items, add a sale, match: one item left, same after reopening
def test_record_over_then_check(tmp_path): ...  # place recorded with a new item before the check: the sale still pairs with the old one
```
- [ ] **Step 2:** Run the tests. Expected: FAIL, module missing.
- [ ] **Step 3: Implement** spec section 4. Candidates were recorded no later than the sale's `first_seen` and are unsold or tied to a sale being decided again. An item without a listing price counts as a candidate at every price and forces `HOVER`.
- [ ] **Step 4:** Run the tests. Expected: PASS. **Step 5:** Commit `"add matching rules"`.

### Task 10: Layout and calibration

**Files:** Create `ledger/layout.py`, `tests/test_layout.py`

**Interfaces:**
- Consumes: `read_lines`, `read_strip`, `read_grid`, `read_history`, `ReadError`
- Produces:
  - `Layout(width: int, height: int, grid_x: float, grid_y: float, pitch: float, empty_slot: bytes)`; values in real window pixels
  - `calibrate(window: Image, corners: tuple[int, int, int, int] | None = None) -> Layout`, raising `CalibrationError(message, step)`; `corners` comes from the manual page
  - `still_fits(window: Image, layout: Layout) -> bool`
  - `to_reference(window: Image, layout: Layout) -> Image`; the readers only ever get this picture
  - `to_window(layout: Layout, x: float, y: float) -> tuple[int, int]`
  - `Rect(x: int, y: int, w: int, h: int)`; `BAR_AREA = Rect(60, 1064, 805, 72)`, `PRICES_AREA = Rect(890, 130, 680, 1020)` in reference pixels
  - `bar_rect(layout: Layout, scale: int) -> Rect`
  - `prices_rect(window: Rect | None, primary: Rect) -> Rect` in screen pixels: `PRICES_AREA` scaled by window height / 1440; without a game window, the same size centred on the primary screen. Needs no calibration
  - `covers(own: Rect, window: Rect, area: Rect) -> bool`; does a window of the app overlap this reference area of the game
  - `read_grid` gets the optional argument `empty_slot: bytes | None = None`

- [ ] **Step 1: Write the failing tests**

```python
def test_calibrates_user_screen(img_solo7, img_a, img_f): ...  # grid 23,216 within 1 px, pitch 70 within 0.1
def test_reference_size_is_not_resampled(img_solo7): ... # to_reference returns identical pixels
def test_shifted_interface(img_a): ...         # picture moved by (7,5): still found, 28 items read
def test_still_fits_notices_a_shift(img_a): ...
def test_round_trip_within_one_pixel(): ...    # to_window against reference for 1080, 1440, 2160 high layouts
def test_resized_screen(img_a, factor): ...    # 0.751, 1.502: either exactly 28 items or CalibrationError; never another count
def test_no_empty_slot_uses_bundled_picture(): ...
def test_no_merchant_open(img_a): ...          # CalibrationError, "Open a merchant tab"
def test_manual_corners(img_a): ...
def test_bar_area_is_free(img_a, img_b, img_f): ... # no pixel in BAR_AREA has R+G+B above 120
def test_bar_fits_its_area(): ...              # at 1440 high and every scale offered in the default place
def test_prices_open_on_game_monitor():
    main = Rect(0, 0, 2560, 1440)
    assert prices_rect(main, main) == Rect(890, 130, 680, 1020)
    assert prices_rect(Rect(2560, 0, 2560, 1440), main) == Rect(3450, 130, 680, 1020)
def test_prices_without_game(): ...            # None: 680x1020, centred on the primary screen
def test_covers(): ...                         # default place covers the sales list area, not the grid; on another monitor neither
def test_label_contrast(): ...                 # white on each label colour, and text on dark colours: 4.5 or more
```

- [ ] **Step 2:** Run the tests. Expected: FAIL, module missing.
- [ ] **Step 3: Implement.** Start from `height / 1440`. Search the border lines within 15 scaled pixels of their expected place, in the real picture, by the border colour of Task 4; each side must be found over 95% of its length. `to_reference` crops and resamples only if origin or pitch differ by more than 0.5 px or 0.05. Self-check: 12x12 slots, no slot difference between 3 and 10, no item border share between 72 and 88. Any miss raises `CalibrationError` with the step that failed.
- [ ] **Step 4:** Run the tests. Expected: PASS. **Step 5:** Commit `"add layout and calibration"`.

### Task 11: Windows layer and live check

**Files:** Create `ledger/win.py`, `ledger/check.py`, `tests/test_win.py`

**Interfaces:**
- Produces:
  - `GameWindow(x: int, y: int, width: int, height: int)`; `find_game() -> GameWindow | None`, only if the foreground window's title is `Path of Exile 2`
  - `capture(window: GameWindow, own: Sequence[QWidget]) -> Image` in real pixels, without the app's `own` windows
  - `mouse_in(window: GameWindow) -> tuple[int, int]` in window pixels; the controller converts with `Layout`
  - `to_screen(window: GameWindow, x: int, y: int) -> tuple[int, int]` from window pixels
  - `Hotkeys(QObject)` with `bind(action: str, keys: str) -> bool`, `set_active(on: bool)` and signal `pressed(str)`; keys are registered only while active

- [ ] **Step 1: Write the failing tests** for what needs no game: window pixels to screen and back at 100%, 125% and 150% display scaling; `find_game()` is `None` with another window in front (lookup monkeypatched); `MOD_NOREPEAT` is passed to `RegisterHotKey`, so a held key is one press; `set_active(False)` unregisters every key; `capture` calls, in this order, opacity 0 on each visible own window, `DwmFlush` twice, one grab, old opacity back, also when the grab raises.
- [ ] **Step 2:** Run them. Expected: FAIL. **Step 3: Implement** with `ctypes` (`GetForegroundWindow`, `GetClientRect`, `ClientToScreen`, `GetCursorPos`, `RegisterHotKey`), a Qt native event filter and `QScreen.grabWindow(0, ...)`. Account for Windows display scaling.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Implement `python -m ledger.check`:** it shows a plain red 300x300 test window over the grid. F7 captures once without that window, calibrates, prints what the readers found and saves the image plus a copy with the found slots, rows and app areas drawn in.
- [ ] **Step 6: User check, required before Task 12.** In game: one press per merchant tab, the whole Sales History from top to end, and ten hovered sold items including long rares and, if available, items with runes, desecrated or fractured stats and an unidentified item. The user confirms the output, that the red test window was visible in the game but is not in the saved image, that the drawn lines sit exactly on the game's slots, that Exiled Exchange 2 still works beside it, and that none of the five default keys is used in the game's own key list. Add failing images to `docs/reference/` with tests and fix the readers first.
- [ ] **Step 7:** Commit `"add window capture and live check"`.

### Task 12: Overlay

**Files:** Create `ledger/overlay.py`, `ledger/bar.py`, `ledger/theme.py`, `ledger/settings.py`, `tests/test_overlay.py`, `tests/test_settings.py`

**Interfaces:**
- Consumes: `Row`, `Sale`, `View`, `GridItem`, `GameWindow`, `to_screen`
- Produces: `label_position(row: Row, width: int) -> tuple[int, int]`; `item_rect(item: GridItem) -> tuple[int, int, int, int]`; `Overlay(QWidget)` with `show_view(window, view)`, `hide_bars()`, `show_labels(window, rows, sales)`, `show_message(window, text)`, `clear()`; `Bar(QWidget)` with signal `clicked(str)` (`"record_tab"`, `"record_all"`, `"check"`, `"prices"`, `"overlay"`), `set_progress(text: str, done: int, total: int, tabs_left: int, mode: str | None)`, `set_key_problem(action: str, problem: str | None)`
  - In `ledger/settings.py`: `Look(style: str, colour: str, opacity: int, width: int, tick: bool)`, style is `border`, `fill` or `both`; `Settings(keys: dict[str, str], red: Look, green: Look, grid_lines: bool, label_seconds: int, bar_scale: int, bar_width: int | None, bar_position: tuple[int, int] | None, prices_place: Rect | None, monitors: str)` with `load(path) -> Settings`, `save(path)`, `reset_look()`, `reset_places()`, `use_monitors(key: str) -> bool`; the last one stores a new key, clears `bar_position` and `prices_place` if it differs, and returns whether it did
  - `monitor_key(screens: list[tuple[Rect, float]], primary: Rect) -> str`; same text for the same places, sizes, scaling and primary screen in any order
  - In `ledger/theme.py`: `apply_dark(app: QApplication) -> None`

- [ ] **Step 1: Write the failing tests**

```python
def test_label_on_name_line(): ...        # name_right 1321, width 80 -> x == 1433, y == row.y
def test_long_name_uses_price_line(): ... # name_right 1471, width 80 -> y == row.price_y
def test_mouse_passes_through(): ...      # WindowTransparentForInput, WindowStaysOnTopHint, WindowDoesNotAcceptFocus
def test_colours(): ...                   # the colours from Global Constraints
def test_item_rect(): ...                 # GridItem at (0,8), 2x2 -> (23, 776, 140, 140)
def test_bar_does_not_take_focus(): ...   # WindowDoesNotAcceptFocus is set; the bar itself does accept clicks
def test_active_button_is_highlighted(): ...
def test_bar_scales(): ...                # 70 to 200 percent, clamped outside
def test_narrow_bar_shows_icons_only(): ... # labels hidden, tooltips hold name and key
def test_bar_remembers_size_and_place(): ... # a place outside all screens falls back to the default
def test_bar_hides_when_idle(): ...       # after 20 s; not while recording or under the mouse
def test_long_messages_fit(): ...         # every message text fits the bar at 100% without being cut
def test_sold_price_fits_slot(): ...      # "1234.5 exalted" inside 70x70 at 13 px or larger
def test_pixels_line_up(): ...            # rendered red border is within 1 px of the slot at 100%, 125%, 150% scaling
def test_bar_counters(): ...
def test_look(style): ...                 # render one item: border only, fill only and both colour the expected pixels

# test_settings.py
def test_defaults():
    s = Settings()
    assert s.keys == {"check": "F7", "overlay": "F3", "record_tab": "F8", "record_all": "F10", "prices": "F11"}
    assert s.red == Look("both", "#E03131", 35, 3, False) and s.green == Look("both", "#40C057", 35, 3, True)
def test_round_trip(): ...
def test_reset_look_keeps_keys(): ...
def test_changed_monitors_reset_places(change): ...  # removed, added, moved, other resolution, scaling or primary: both places None, scale and keys kept
def test_same_monitors_keep_places(): ...            # also when listed in another order
def test_same_key_twice_is_refused(): ...
def test_bad_values_fall_back_to_defaults(): ...  # unknown style, opacity 300, invalid colour, damaged file
```

- [ ] **Step 2:** Run. Expected: FAIL. **Step 3: Implement.** A label fits the name line if `name_right + 12 + width <= 1513`, and ends at x 1513. The bar follows spec section 3, "The bar": Qt-drawn icons, no image files. A view draws thin 12x12 grid lines, red items, green items with a small tick if set, an amber outline with the recorded price on each sold slot, and a 6 px bar on top of each tab. Labels clear after 15 s. Red items stay until copied, paused or hidden; a finished tab's green clears after 5 s, sold slots after 15 s. Everything hides when the game is not in front. Confirmed labels end with a check mark.
- [ ] **Step 4:** Run. Expected: PASS. **Step 5:** Commit `"add overlay"`.

### Task 13: Controller and recorded prices

**Files:** Create `ledger/prices.py`, `ledger/app.py`, `tests/test_prices.py`, `tests/test_app.py`

**Interfaces:**
- Consumes: everything above
- Produces: `Controller(store, flow, intake, settings, overlay, bar, prices, capture, mouse, find_game, screens, clock)`; `prices` has `open_at(rect)`, `close()`, `is_open`, `rect` and signal `moved(rect)`. Methods: `key(action: str)`, `click(action: str)`, `clipboard_changed(read_text: Callable[[], str])`, `mouse_tick()`
  - `Controller.health -> Health`; `Health(game_found: bool, key_problems: dict[str, str], ocr_ok: bool, calibration_problem: str | None, last_key: str, last_copy: str)`; the last two are result texts without item names
  - `PriceLine(item_id: int, tab: str, group: str, place: str, name: str, price: Price | None, status: str, seen: datetime)`; status is `in tab`, `sold`, `sold?` or `not sold`; place is `"row 1, 4"`, counted from 1
  - `price_list(data: Data) -> list[PriceLine]`, `sums(lines: list[PriceLine]) -> dict[tuple[str, str], dict[str, Decimal]]` keyed by group and status, `incomplete_tabs(data: Data) -> list[str]`

- [ ] **Step 1: Write the failing tests**, with fakes that count reads:

```python
# test_prices.py
def test_lines_sorted_by_tab_then_slot(): ...   # Solo 2 before Solo 10, then Guild
def test_statuses(): ...                        # present, gone, sold, not_sold
def test_sold_uses_history_price(): ...         # listed 10 chaos, sold for 8: 8 chaos
def test_sums_keep_currencies_and_status_apart(): ...
def test_item_without_price_is_listed_not_summed(): ...
def test_incomplete_tabs(): ...                 # never read, unrecorded items, or an unfinished round

# test_app.py
def test_full_cycle_without_history(): ...      # record 3 items, one slot empty, quick check: one "sold?" with tab and price
def test_full_cycle_with_history_afterwards(): ... # then the sale appears in history: same item "sold", sum not doubled
def test_prices_never_read_the_screen(): ...     # key and click: no capture
def test_prices_open_at_default_then_toggle(): ... # prices_rect of the game window; second press closes
def test_dragged_prices_return_to_that_place(): ... # on another monitor, also after a restart
def test_prices_reset_after_monitor_change(): ... # at opening, and for an open list when the game comes to the front
def test_prices_close_when_covering_a_read_panel(): ... # history read, list at default: closed; on another monitor: stays
def test_prices_hide_with_game_only_on_its_monitor(): ...
def test_capture_gets_all_own_windows(): ...      # overlay, bar and price list
def test_repeated_clipboard_notice_counts_once(): ... # same text within 300 ms: one copy; an identical item stays unconfirmed
def test_locked_clipboard(): ...                  # read_text raises: item stays red, "Press Ctrl+C again"
def test_first_read_calibrates_and_shows_grid(): ...
def test_failed_calibration_records_nothing(): ...
def test_new_window_size_calibrates_again(): ...
def test_one_capture_per_press(): ...             # also with merchant and history both open
def test_nothing_is_read_when_game_not_in_front(): ...
def test_clipboard_read_once_and_only_while_recording(): ...
def test_mouse_tick_never_captures_or_reads_clipboard(): ...
def test_clicking_read_buttons_only_shows_the_key(): ...  # record_tab, record_all, check: no capture, "Press F8"
def test_clicking_active_record_button_stops(): ...
def test_each_key(): ...                          # all five actions
def test_overlay_off_and_on(): ...                # off hides everything and ignores copies; on shows the bar only
def test_keys_active_only_with_game_in_front(): ...
def test_both_open_settles_sales_before_recording(img_solo7): ...  # no round: a matched item whose place still looks full is red after one press
def test_only_history_open(): ...                # labels, no merchant error shown
def test_only_merchant_open(img_solo7): ...      # recording, no history error shown
def test_neither_open(): ...                     # "Open a merchant tab or Sales History"
def test_hover_popup_covering_grid_does_not_record(): ...
def test_mouse_in_tab_strip_pauses(): ...         # x 57-793, y 172-212: grid hidden, tab bars kept
def test_mouse_on_scroll_arrow_hides_bars(): ...  # x 20-56 or x 794-875
def test_steady_needs_same_item_for_100_ms(): ... # from mouse_tick positions with a fake clock
def test_mouse_on_grid_skips_recording_only(): ... # history rows are still labelled
def test_check_labels_rows(img_a): ...            # item "Glyph Scar Sapphire" 10 chaos in Guild 3, non-baseline: label Guild 3
def test_message_says_whether_to_keep_scrolling(): ...
def test_hover_uses_row_under_mouse(img_a, img_c): ...
def test_hover_without_list_reading(): ...        # "Press F7 once with the mouse off the list"
def test_list_reading_expires_when_overlay_is_hidden(): ...
def test_reader_error_becomes_message(): ...
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement the controller.** `record_tab`, `record_all` and `check` each take one capture, calibrate if this size is new or `still_fits` is false, convert it with `to_reference` and pass it on: (1) if the last list reading has a row under the mouse, look for a popup there and stop if one is found; (2) read Sales History if open, add sales, match, show labels; (3) read the merchant tab if open and the mouse is off the grid, with `Flow.record` or `Flow.check`. A missing panel is not an error unless both are missing. `mouse_tick()` runs every 20 ms, only while a flow is running. The store is saved after every change.
  - Every capture gets all visible windows of the app. After a read, the price list closes if it `covers` a panel that was read.
  - `prices` opens at `settings.prices_place`, otherwise at `prices_rect`. `use_monitors` runs when the list opens and when the game comes to the front; if it returns true, an open list and the bar move to their defaults. `moved` stores the place.
  - Clipboard: the same text within 300 ms of the last one is ignored. Windows can send several notices for one Ctrl+C, and a deliberate second press takes longer.
- [ ] **Step 4:** Run `pytest -v`. Expected: all PASS, including `test_safety.py`. **Step 5:** Commit `"add controller and recorded prices"`.

### Task 14: Windows, tray icon and start

**Files:** Create `ledger/window.py`, `ledger/tray.py`, `ledger/__main__.py`, `tests/test_window.py`

**Interfaces:**
- Consumes: `Controller`, `Health`, `Store`, `Settings`, `price_list`, `sums`, `incomplete_tabs`, `apply_dark`
- Produces: `MainWindow(QMainWindow)`, `PricesWindow(QWidget)` with what `Controller` expects of `prices`, `Tray(QSystemTrayIcon)`, `StatusLine(name: str, ok: bool, text: str)`, `status(health: Health) -> list[StatusLine]`, `main() -> int`

- [ ] **Step 1: Write the failing tests**

```python
def test_prices_window_takes_no_focus(): ...      # WindowDoesNotAcceptFocus and WindowStaysOnTopHint; buttons still work
def test_mark_not_sold(): ...                     # only offered on "sold?" lines; state becomes not_sold
def test_incomplete_tabs_are_named_on_top(): ...
def test_second_start_opens_the_first(tmp_path): ... # lock held: returns 0, writes the "show" file, no second tray icon
def test_tray_entries(): ...                      # Open, Recorded prices, Open data folder, Quit
def test_quit_saves_and_frees_keys(): ...
def test_first_start_shows_steps(): ...           # empty store: three steps; each ticked when done; gone when all are done
def test_status_names_each_problem(problem): ...  # game not found, key taken, English recognition missing, calibration failed, last copy refused: each with what to do
def test_log_is_bounded_and_private(tmp_path): ... # at most 3 files of 1 MB; after a full cycle no item name, price or copied text in it
def test_error_is_logged_and_shown(): ...         # an unexpected exception: bar message "Something failed. See Status", app keeps running
```

- [ ] **Step 2:** Run `pytest tests/test_window.py -v`. Expected: FAIL, module missing.
- [ ] **Step 3: Implement the main window** with these pages:
  - **Tabs:** name, group, items, complete or how many left, last checked; for the selected tab its items with price and stats; `Skip` for a tab number that does not exist.
  - **Sales:** every history row, including unidentified ones; `Start again`.
  - **Look and keys:** every setting of spec section 3, live preview, `Reset to defaults`, `Reset places`.
  - **Calibration:** calibrate again, or drag two grid corners on the last failed picture, kept in memory only.
  - **Status:** the lines of spec section 3.7, the non-affiliation sentence and `Open log`.
  - `New league` archives the data file after a confirmation.
- [ ] **Step 4: Implement the prices window** of spec section 3.5, tray icon and `main`. Single instance: `QLockFile` in the data folder, not `QLocalServer`, which needs QtNetwork. A second start creates an empty file `show` there; the first one watches the folder with `QFileSystemWatcher`, deletes the file and opens its window. Log: `RotatingFileHandler`.
- [ ] **Step 5:** Run `pytest -v`. Expected: all PASS, including `test_safety.py`. **Step 6:** Commit `"add windows, tray icon and start"`.

### Task 15: Guide and trial

**Files:** Create `README.md`, `start.bat`

- [ ] **Step 1:** Write `README.md` for the user: install, first-time recording, daily use, meaning of each label, the limit in spec section 4, where data is stored and how to delete it, the GGG rules followed, the non-affiliation sentence, that no approval by GGG exists, and a "Nothing happens" section that follows the Status page. `start.bat` starts the app with no console window.
- [ ] **Step 2: Safety check.** `pip-audit -r requirements.txt` reports no known problem. While the app runs through one full cycle, `Get-NetTCPConnection -OwningProcess <pid>` and `Get-NetUDPEndpoint -OwningProcess <pid>` list nothing.
- [ ] **Step 3:** With the user: press F7 once with Sales History open to set the starting point, then Record all tabs until every tab is complete.
- [ ] **Step 4: Trial, two weeks of real sales.** The user hovers every automatic label to confirm it. **Pass: zero wrong labels** among items recorded before they sold. A wrong label stops the trial: add a failing test, fix, restart.
- [ ] **Step 5:** Re-read GGG's developer policy and note the date in `README.md`. Commit `"add guide"`.
