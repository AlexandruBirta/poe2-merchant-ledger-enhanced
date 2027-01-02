# Architecture

## Flow of one key press

```text
win.Hotkeys -> Controller.key -> _read(action)
   win.capture (one picture) -> layout (find the grid, scale to 2560x1440)
   1. mouse on a labelled row and a popup is open -> history.read_popup -> matching.match_popup
   2. Sales History open -> history.read_history -> intake.add -> matching.match_sales -> finish_check
   3. merchant tab open  -> tabs.read_tab -> flow.record / flow.check -> recording.Recorder
   overlay, bar and window show the result
```

Sales are always settled before the merchant tab is recorded. Ctrl+C goes `__main__` -> `Controller.clipboard_changed` ->
`items.parse_item` -> `flow.copy`, only while a recorder is active and the game is in front. When nothing is red any more, the recorder
stays active for 2 minutes with `only_prices`: a copy can then change a price and nothing else.

## Modules in `ledger/`

| Module | Job |
|---|---|
| `__main__.py` | Builds everything, single instance (lock file, `show` file), log, start errors |
| `app.py` | `Controller`: the only place that joins reading, deciding and showing. `Health` feeds the Help page |
| `win.py` | The only file with ctypes: front window, capture, mouse position, hotkeys |
| `ocr.py` | Windows OCR in its own thread. `ReadError`, `PanelNotOpen` |
| `tabs.py` | Merchant grid, tab names, the game's tab list, item icons |
| `history.py` | Sales History rows, scrollbar, hover popup |
| `items.py` | Copied item text to `Item`, prices, `canonical` text |
| `layout.py` | Calibration and all coordinate conversion, places of bar and price list |
| `recording.py` | One tab: what is red, what a copy turns green, what has gone |
| `flow.py` | One tab or all tabs, what is left, `View` for the overlay |
| `intake.py` | Adds visible sales to the stored list without doubles. The most delicate file |
| `matching.py` | Which tab did a sale come from |
| `store.py` | `data.json`: load, atomic save, backup, archive |
| `settings.py` | `settings.json`: keys, look, places |
| `payout.py` | Guild money since the last payout, shares, the report, marking and undoing |
| `autostart.py` | The entry in the user's Windows start list. Tests replace `_run_key`, never touch the real one |
| `prices.py`, `home.py` | Plain data for the price list and the Home page |
| `overlay.py`, `bar.py` | Drawn over the game |
| `main_window.py`, `window.py`, `tray.py`, `theme.py` | Main window, its bigger parts and the price list, icon, one style sheet |
| `screens.py` | Real pixels to Qt units on monitors with display scaling |
| `check.py` | Separate live test tool, saves pictures to `check-output/` |

## Data

- `Tab`: `complete`, `skipped`, `checked_at`, `recorded_at` (start of the last full recording that reached it).
- `StoredItem.state`: `present` -> `gone` (assumed sold, "sold?") -> `sold` (paired with a sale) or `not_sold`. `item` is None
  until it was copied once. `new_here` marks items that may have been moved from elsewhere.
  `listed_at` is the first recording and stays when the item moves or gets another price, unlike `recorded_at`.
- `Sale`: newest first. `baseline` = listed at the starting point. `gap_below` = older sales below were never read.
  `confirmed` = stats compared. `final` = the label no longer changes except by a hover.
  `paid_at` = paid out to the guild. All sales of one payout have the same time.
- `sales_checked_at`: when the last check that read all new sales began at the top of the list, for the reminder.
- `Round`: a running recording, mode `current` or `all`. It survives a restart.

Times have a time zone. Amounts are `Decimal`. Loading checks version, tab names, states and amounts. If the format changes, raise
`VERSION` in `store.py` and convert old files (see `_from_json`): an unknown version counts as damaged.

## Rules the code relies on

- **Coordinates:** readers work in reference pixels (2560x1440). Only `layout.py` converts. Screen places are real pixels, Qt units
  only inside `screens.py` and `win.to_logical`.
- **Compare names with `canonical()`**, never directly: OCR confuses I, L, 1 and O, 0.
- **An item is a candidate for a sale only if `recorded_at <= sale.first_seen`.**
- **Pairing:** name and price must fit items of one tab only, otherwise `HOVER`. Never recorded: `UNKNOWN`.
- **Equal offers in one tab:** the list cannot tell which was sold. `Recorder._correct_sales` corrects it at the next look at the tab.
- **Solo and guild:** an equal item in the other group is never taken for a moved one. Both stay candidates.
- **Intake:** a page is accepted only if its place among the stored rows is certain. Three rows of overlap (`OVERLAP`). Rows that may
  already be known wait for the next page.
- **Recorder:** pause it after every refused reading, and whenever the open tab may have changed (mouse on another tab's name in the strip or
  in the game's tab list, on a scroll arrow, lost calibration, window size, overlay off). The open tab's own name does not count.
- **Refused readings** raise `ReadError` with a fixed text. It goes to the bar, the Help page and the log, so never put item text in it.
- **New price after a check:** accepted only if the copied text equals the recorded item in everything but the price, and has a price.
  So a copy in another tab or in the stash cannot change a record, unless an equal item is there.
- **Errors in Qt slots** must end in `Controller.failed`, which logs only the type and place of an error.
- **Game text is shown as plain text** (`Qt.TextFormat.PlainText`), never as HTML.
- **Settings:** the same `Settings` object is shared by all parts, so change it in place.
- Colours and sizes belong in `theme.py`. Text is 17 px (`TEXT_SIZE`), because 13 px was too small for the owner at 2560x1440 without
  Windows scaling. After a change, draw all pages, also `small`, `80` and `150`.
- **Sizes:** `theme.style(size)` scales every `px` above 2 in the style sheet. Each window sets its own sheet, never the whole app.
  Sizes that are set in code are scaled in `MainWindow._use_sizes` and `PricesWindow.set_size`. The price list stops at 125 %, because its
  place beside the game cannot grow.
- **Keys:** choosing a used key swaps the two (`Settings.set_key`). Two actions never share one. `COLOURS` in `overlay.py` is shared by the overlay and the Sales page.
