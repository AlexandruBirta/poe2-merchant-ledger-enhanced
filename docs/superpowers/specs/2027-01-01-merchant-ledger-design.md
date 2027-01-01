# PoE2 Merchant Ledger: design

Date: 2027-01-01. Status: background for later iterations. **Iteration 1 is defined in
`2027-01-01-iteration-1-design.md`, which wins where they differ.** No code written.
Where this differs from `poe2 merchant ledger plan.md`, this document wins (see section 12).

## 1. Intent

The user sells from one account with solo merchant tabs (green, named with numbers) and three guild tabs
(purple, `Guild 1` to `Guild 3`, the last three on the right). The game's Sales History does not say which tab an
item came from. The tool shows that next to each sale, and keeps totals so solo profit and guild profit can be split.

**Main principle:** a wrong label is worse than UNKNOWN.

## 2. Goals, non-goals, anti-goals

Goals
- A colour-coded tab label to the right of each item name in Sales History.
- A local ledger with solo and guild totals per currency, manual correction and CSV export.

Non-goals
- Live tracking, price checking, currency conversion, several accounts, distribution to others.
- Labelling sales of items that were never recorded. Everything sold before first use starts as UNKNOWN.

Anti-goals
- Any contact with GGG's servers, any use of POESESSID, any input sent to the game.
- Hiding the program from GGG. It runs openly under its own name.

## 3. Rules the tool must obey

From GGG's developer docs and Terms of Use, read 2027-01-01:

| GGG rule | What the tool does |
|---|---|
| One screen or clipboard read per manual key press | Each press causes exactly one read. No timers, no scanning loop, no automatic panel detection |
| The user must know what is done with the data | Every read shows a short on-screen result |
| No interaction with the game or its files | No memory access, injection, file changes, or simulated keys or clicks |
| Reverse-engineering undocumented endpoints is forbidden | No network code at all |

Residual risk: GGG approves no tool individually and its privacy policy says it can collect a list of running
programs. This design follows the written rules as we read them; nobody but GGG can guarantee an outcome. The user can
ask GGG support for confirmation. Re-read the rules before first use and after major patches.

## 4. Approaches considered

| Approach | Trade-off | Outcome |
|---|---|---|
| **Combination:** copied item text plus screen read on key press | Exact names and known slots; one copy per new item | **Chosen** |
| Screen only | Less effort, but the history shows names and no icons, so tab pictures cannot be linked to sales | Rejected |
| Copied text only | Simple, but no automatic reading of sales | Rejected |
| Website data with POESESSID | IDs and tab names, but undocumented endpoints, visible to GGG | Rejected by the user's no-tracking requirement |

## 5. How it is used

Three configurable hotkeys: **Record tab**, **Check sales**, **Hide labels**.

**First time:** open each merchant tab and press Record tab. The app asks for that tab's name and position once, and
proposes GUILD for the last three. The user confirms.

**Listing items**
1. Open the tab, move the mouse off the grid, press Record tab. Slots with no saved details get an outline.
2. Hover over each outlined item and press Ctrl+C. A message confirms, for example `Guild 3: 27 of 28 saved`.
3. Press Record tab again to finish. This proves the same tab is still open, and only then are the copies saved.

**After being away:** press Record tab in each tab to note emptied slots, then open Sales History and press Check
sales. Scroll and press again for older rows.

```text
SOLD:  Armageddon Bliss Sapphire            [Guild 3]   purple
FOR:   17x Divine Orb
SOLD:  Ventor's Gamble Gold Ring                [Tab 5]   green
FOR:   5x Exalted Orb
SOLD:  Infernal Chiming Staff of Vanquishing
FOR:   6x Exalted Orb                         [HOVER]   amber
```

Labels are right-aligned on the name line. If the name leaves too little room, the label drops to the price line of the
same row. Labels ignore the mouse. They disappear on Hide labels, when the game loses focus, or after 15 seconds
(configurable), because the app cannot see that the list was scrolled.

## 6. Recording tabs

- **Which tab:** compare the selected tab's picture with the pictures saved at setup. Text reading alone failed on the
  green number tabs. The name and colour act as a cross-check. No match or a disagreement: save nothing and ask.
- **Selected tab:** it is about 24% brighter than other tabs of its colour.
- **Grid:** 12 by 12 slots. A slot is empty if it looks like the known empty-slot picture. Measured: empty slots differ
  by 0, occupied ones by 15 or more. Item borders separate multi-slot items: real borders score 95% or more, lines
  inside an item 69% or less. Both reference tabs came out right (28 and 50 items). Other grid sizes are refused.
- **Unclear capture:** if a tooltip or window covers the grid, save nothing and say why.
- **Copied text:** accepted only while the game is in front, a recording is open and the text is a PoE2 item. The
  clipboard-change notification from the user's Ctrl+C triggers one read. The mouse position gives the slot.
- **Copied format:** lines in braces are modifier headings and are kept as extra detail only. Rolls are written with
  their range, as in `12(8-12)%`; store the value 12 and the range separately. The `Note:` line gives the price. Other
  price forms than `~b/o` are stored as they are, and that item then needs `HOVER`.
- **Copy checks:** the slot must be occupied in the open recording, and the item's size must be plausible. Otherwise
  refuse it with a message.
- **Wrong-tab protection:** copies stay pending until the closing press shows the same tab. If it shows another tab,
  they are held for review and never used for matching until confirmed.
- **Later recordings:** same icon in the same slot keeps its details. An emptied slot marks the item *gone*, not *sold*.
  A changed icon marks the old item gone and the new one as needing details.
- **Moved items:** if the same full text is copied elsewhere after an item went missing, treat it as moved.
- **Known blind spot:** swapping one item for another with the same icon in the same slot is invisible. Re-copying the
  slot corrects it. The app says so in its help text.

## 7. Reading Sales History

- Enlarge the panel 2x and use Windows' built-in text recognition. Tested on two reference screenshots: all 23 names and
  all 22 visible prices recoverable. The dots of cut-off names are sometimes lost, so a name reaching the right edge of
  its row is treated as possibly cut off.
- Parse amounts with known fixes (`I` or `l` for 1, `O` or `o` for 0). An amount that still does not parse is flagged,
  never guessed.
- A row cut off at the panel edge is skipped.
- **Hover popup:** if a Check sales press finds an item popup, read that item instead of the list. The popup is
  see-through, so first keep only bright pixels, then recognize text. Tested on the reference hover screenshot: without
  the filter some stats were lost; with it both name lines and all five stat lines were correct. The dim labels
  (`Armour`, `Block chance`) were lost, so match on name and stat lines only. The mouse position and the last list
  reading identify the row. If that is unclear, ask the user to pick the row.
- **No sale time is shown.** Store "first seen" and "previous check", and never present them as the sale time.
- **Duplicates:** rows have no ID. Line up the visible rows, in order, with the stored list and add only rows newer
  or older than the overlap. If the overlap is missing or fits in more than one way, label the rows but ask before
  saving.
- **First check:** the rows already there are the starting point. They are never labelled automatically.
- **More than one screen of new sales:** rows are held until the user scrolls far enough down to meet known rows.
- If the history search box contains text, label rows but save nothing, since the order is incomplete.

## 8. Matching

**A name alone never decides, for any rarity.** Rares, jewels, magic items and uniques all follow the same rules.

Candidates are recorded, unsold items whose displayed name equals the row's name, ignoring case. A name ending in dots
matches by its visible beginning.

### Automatic label

All of these must hold, otherwise the row shows `HOVER`:

1. The candidate's slot was seen empty in the latest recording of its tab.
2. It is the only candidate that is gone. Candidates still in their slots do not block it.
3. No other unmatched sale has the same name.
4. The sale price equals the recorded listing price. If the price is not known, the row shows `HOVER`.
5. No item with missing details has disappeared unexplained. The user can clear such an item in Review.
6. The sales list has no gap since the previous check (section 7).

Several sales and several gone candidates with the same name are labelled automatically only if there are equally many of
each, their prices pair up exactly, and all candidates listed at the same price were in the same tab.

When tabs need re-recording, the app names only the tabs that hold candidates, for example `Record Guild 3 and Tab 5`.

### HOVER: proof by stats

The popup lists stats in a different order from the copied text and without ranges. Compare them as an unordered set,
after removing ranges and ignoring case.

The user hovers over the row and presses Check sales once. The app reads the popup (section 7) and compares all stat
lines with every recorded, unsold item of that name, including items that still seem to be in their slots, because a
swapped item with the same icon looks unchanged.

| Popup result | Label |
|---|---|
| Exactly one item agrees on every stat line | Its tab, marked as confirmed. If its slot still looked full, that slot is flagged for re-copying |
| Several agree, all in one tab | That tab |
| Several agree, all solo or all guild | `SOLO` or `GUILD` without a tab number |
| Several agree across solo and guild, only one is gone | That tab |
| Several agree across both, all gone and sold at the same price | `EITHER`, listing the tabs. Totals are right: one sale is counted for each tab |
| None agree, or a stat line cannot be read | UNKNOWN, listed for review |

Hovering also works on rows that already have a label. If the stats contradict the label, the label is withdrawn and the
sale goes to review.

Every result stores its reason in plain words. These rules replace percentage scores. Sales keep the tab name and group
from the time the item was recorded, even if tabs later change. A manual choice always wins and is never recalculated.

**Remaining limit.** An automatic label can be wrong only if an item that was never recorded sells, and a recorded item
with the same name and the same price was also taken out by hand. After a hover check, the unrecorded item would
also need identical stats. Recording each tab after changing it closes this gap.

## 9. Main window

- **Sales:** first seen, item, price, tab, group, reason; filters and CSV export. Totals per currency for solo, guild
  and unknown.
- **Review:** unknown sales with candidates; held copies; uncertain duplicates.
- **Tabs:** name, position, group, items saved, slots missing details, last recorded.
- **Settings:** hotkeys, label position and duration, league, debug images.

Records are kept per league, using the league chosen in Settings.

## 10. Parts and technology

Python 3.12 (3.12.3 is installed), PySide6 for window and overlay, `sqlite3`, Windows text recognition, Pillow and
NumPy for image comparison. No SQLAlchemy, OpenCV or Tesseract unless testing shows a need.

| Part | Responsibility | Depends on |
|---|---|---|
| Input | Registered hotkeys and clipboard notification; no keyboard hook | Windows |
| Capture | One image of the game window per request | Windows |
| Tab reader | Image to tab and slots | none |
| History reader | Image to ordered sale rows with positions | Text recognition |
| Item parser | Copied text to item | none |
| Matcher | Sale plus saved items to result and reason | none |
| Store | SQLite: tabs, recordings, items, sales, manual decisions | SQLite |
| Overlay and window | Display only | Store, Matcher |

The readers, parser and matcher take plain data, so they can be tested with saved screenshots and no game running.
Panel positions are found relative to window size, with calibration in Settings. First supported layout is the user's
own screen; others need their own reference screenshot.

**Security and privacy:** no network code; a test fails the build if a network module is imported by the app. Pinned
dependencies. No administrator rights. Data lives in `%LOCALAPPDATA%\PoE2MerchantLedger`. Captures are discarded after
reading unless debug images are switched on. Each save is one SQLite transaction, with a daily backup copy. CSV cells
that could run as spreadsheet formulas are escaped.

## 11. Build order and checks

Settled with the user's samples in `docs/reference/`: Ctrl+C works in the merchant tab, and its text includes every stat
and the listing price (`Note: ~b/o 4 chaos`).

Also settled: the newest sale is at the top, the game runs in borderless windowed mode, a selected green tab is
recognizable, and Ctrl+C does **not** work in Sales History, so the hover popup is always read from the screen.

The detailed build plan is `docs/superpowers/plans/2027-01-01-merchant-ledger-iteration-1.md`.

1. History reader, list and hover popup → reads the reference screenshots exactly.
2. Item parser and matcher → tests for every rule and table row in section 8,
   reordered tabs and repeated checks.
3. Store → survives restart and an interrupted save; the same sale is never stored twice.
4. Tab reader and recording → correct tab and occupied slots on screenshots; wrong-tab copies are held.
5. Hotkeys and overlay → exactly one read per press; labels align; mouse clicks pass through.
6. Main window, review and CSV.
7. Trial: two weeks of real sales, with the user checking labels. **Target: zero wrong labels.** UNKNOWN is acceptable
   and its causes are reviewed.

Packaging as an `.exe` comes after the trial, if wanted. A sale reminder based on the game log is a possible later
addition, once we know the log records sales.

## 12. Changes from the original plan

- Removed: scan interval, automatic panel detection, official or website APIs (none offer PoE2 merchant data
  within the rules).
- Replaced: percentage confidence by explicit rules; position-only grouping by the confirmed tab list, with the last
  three proposed as GUILD.
- Added: closing press against wrong-tab copies, handling of cut-off names, duplicate detection without sale times.
