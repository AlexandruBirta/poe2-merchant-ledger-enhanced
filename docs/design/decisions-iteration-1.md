# Decisions made while building iteration 1

Where the app differs from the plan, why, and what it costs if the decision is wrong. Later lines replace earlier ones.

- Setup: repo folder is poe2-merchant-ledger-enhanced, app name "PoE2 Merchant Ledger Enhanced", data folder %LOCALAPPDATA%\PoE2MerchantLedgerEnhanced — user's latest request renames the app — cost if wrong: rename
- Setup: repo-local git identity "PoE2 Merchant Ledger Enhanced <noreply@localhost>" — none was configured and the repo will be published — cost: user sets own identity later
- Task 1: PySide6-Essentials instead of PySide6 — same library without web browser, PDF and network-heavy add-ons, smaller install — cost if wrong: one word in requirements.in
- Task 1: pytest-xdist and pytest-timeout added as dev tools — faster test runs, no hangs — none
- Task 1: the user's original plan file is not committed — it stays in the workspace root unchanged — none
- Task 2: names, labels and amounts are read from separate crops, amounts up to six times with all findings equal — one pass lost 2 of 22 amounts on the screenshots — cost: 0.3 s per read
- Task 2: cut-name limit is x 1472 (plan 1465) — measured: a full name ends at 1470, cut ones from 1482 — cost if wrong: a full name is treated as a beginning, still matched by it
- Task 2: PanelNotOpen(ReadError) and Line.words added — the controller must tell "closed" from "unreadable" — none
- Task 3: stats_agree also accepts equal kinds of stats added up (12% + 18% shown as 30%) — from general PoE knowledge, not seen in a screenshot — cost if wrong: none, the separate form is tried first
- Task 2: rows are found by fixed spacing from any SOLD:/FOR: label instead of needing both — one label was unreadable at some scroll positions — cost: none, hidden rows still refused
- Task 4: empty-slot limit 1.5 (plan 7) and coloured background needed for items — flat black differs by only 5.9, so a dark popup would have counted as empty slots and faked sales — cost if wrong: refused reading with a message
- Task 4: item border = line brighter than its direct neighbours on 92% of its length (plan: 3 px neighbours, 85%) — measured 0.95+ against 0.77-; the planned rule joined two rings into one item — cost if wrong: an item is split or joined, visible as wrong red outline
- Task 4: missing merchant message is "Open a merchant tab first" and PanelNotOpen — one wording — none
- Task 6: Tab.recorded_at and StoredItem.new_here added — needed to know when sold marks end, when a tab is complete, and that one item cancels one move — none
- Task 6: items without stats (gems, unidentified) are never taken for moved — equal by chance; otherwise a real sale would vanish — cost: moving one shows "sold?" until marked Not sold
- Task 6: correcting a copy made since the last key press replaces it without an assumed sale — none
- Task 8: equal sales in a row are placed by the scrollbar only near the top (error grows with depth), otherwise "ambiguous" — measured bar precision about 4% — cost: a message instead of a label
- Task 8: the first check has status "end", message "Starting point set" — nothing older is known, so it must not turn assumed sales into not sold — none
- Task 8: two equal rows join two parts of the list when the rest of the page already fits — 10,000 random lists gave duplicates without this and none with it — cost if wrong: an old gap closes too early
- Task 8: a page that fits except for one misread row adds nothing twice: similar name accepted, otherwise "ambiguous"
- Task 9: an item freed from a wrong pairing returns to "present" if its place is not taken (plan: "gone") — it never went missing, otherwise a false assumed sale appears — none, the next look at the tab decides
- Task 9: a hover that disproves a label makes UNKNOWN final until the next hover — otherwise the next F7 would bring the wrong label back
- Task 9: among items with equal stats the one with the sale's price wins — cost: wrong tab only if equal items were repriced after recording
- Task 10: Sales History alone at an uncalibrated size uses the expected layout — calibration needs the merchant grid — cost: a read error message at unusual sizes
- Task 10: unclear-border check only for other window sizes, band 0.80-0.95 — native borders are measured; narrow items legitimately reach 0.9
- Task 11: pictures are taken with Pillow's ImageGrab (plan: QScreen.grabWindow) — real pixels on every monitor without conversion; tried on the desktop — none
- Task 11: Step 6 (user check in the game) is not done; the user asked for the whole app in one go, so tasks 12-15 continue and the check tool is handed over — cost if wrong: readers need adjustment after the first live run
- Task 12: the bar has two lines, buttons and message (spec: one row) — long messages did not fit beside full button names; still inside the free strip — cost: 64 instead of about 44 px high; in the default place it grows to 112%
- Task 12: messages are shown only in the bar, Overlay.show_message dropped; Overlay.show_labels takes Label objects; ledger/screens.py added for display scaling — spec 3.6 says messages are inside the bar
- Task 13: hover only works while the labels of the last F7 are on the screen (label time, 15 s, renewed by each hover) — without them the list may have been scrolled, and a wrong label is worse than one more F7 — cost: an extra F7 press
- Task 13: read_popup gets the row's position and reads the popup a second time on its own — at some popup places the header was lost or taken for a list row
- Task 13: PricesWindow interface is open_at, close_list, refresh, set_away, is_open, rect_on_screen, moved — close()/rect are taken names of QWidget
- Task 14: the data folder is %LOCALAPPDATA%\PoE2MerchantLedgerEnhanced (plan: PoE2MerchantLedger) — the user renamed the app
- Task 14: calibration is measured again after each start instead of saved per window size; hand-set corners last until the app is closed — automatic, no stale values — cost: corners set by hand must be set again after a restart
- Task 14: the group filter of the price list is part of the tab filter (All tabs, Solo, Guild, Solo 1 ...) — one box less
- Task 14: the main window opens at every start, not only the first — with only a tray icon a start looks like nothing happened
- Task 15: install.bat added (plan: only start.bat) — the user asked for an easy installation
- Task 15: only known currency names count as a price, others are refused — a live test stored the misread "Aoc N" as a currency — cost: a list page with a sale in an unlisted currency is refused until that row is scrolled out of view
- Task 15: Pillow 13.0.0 stays although pip-audit reports CVE-2026-137940 — it needs ImageMath with a crafted TIFF file, the app uses neither; no fixed version exists — cost: pip-audit is not clean
- Task 15: steps 3 and 4 (first recording and two weeks of trial in the game) are left to the user
- Final: a price that cannot be read is stored as "no price" and its sale shows HOVER (replaces the Task 15 ruling that refused the page) — one such sale blocked the whole check — cost: that sale needs a hover
- Final: two different equal rows still join a new page to known sales (replaces the Task 8 ruling for two equal rows) — otherwise a user who keeps 3 rows visible is told to scroll up — cost: about 1 in 9,000 random lists ends a check too early
- Final: F8 on a finished tab during Record all repeats that tab and leaves the round running — the whole round ended before — cost: to leave Record all, click its button

## Second review, 1 January 2027

- The window has a sidebar with Home, Items, Sales, Settings and Help instead of tabs. Home names the next step
- Further clipboard notices within 150 ms after the last handled one are ignored without reading the clipboard — GGG allows one reading per key press, and Windows often sends several notices for one Ctrl+C — cost: a second Ctrl+C within that time does not count
- A fresh reviewer found two critical and ten important problems. All are fixed, each with a test that failed before:
  - one misread row could store sales twice and block later checks: rows are now compared with tolerance, and rows that could be known already wait for the next page
  - a removed tab lost items that had already sold: they stay candidates until the next full check
  - lists with one or two known sales are aligned at their end
  - hovering after scrolling could settle another sale: the scrollbar is compared, and nothing is settled if it moved. If a popup hides the whole handle, scrolling cannot be noticed
  - equal items in solo and guild tabs: both stay candidates — cost: an item moved between the groups and sold before the next full check ends as UNKNOWN
  - a misread popup no longer puts the right item aside for good
  - one Ctrl+C is read once, copied text is never drawn as HTML, an unfinished recording is shown after a restart
  - damaged files: the older copy is used with a message, the unreadable file is kept, and any start error is shown
- All eight small problems known after the first review are fixed, each with a test
- Python 3.14 is preferred, 3.12 still works — python.org has made no Windows installers for 3.12 since 3.12.10 (April 2025). All tests ran on 3.14.11 and 3.12.3

### Left as they are

- if the PC clock is set back during a recording, copied items stay red, also in a new recording, until the clock has passed the old time. F7 shows them green
- "Mark as not sold" cannot be undone. Recording the tab again brings an item back
- with about 5,000 items a copy takes about half a second to save
- any window titled exactly "Path of Exile 2" counts as the game
- with an empty Sales History no starting point can be set

### Security of the packages, checked on 1 January 2027

Every package is the newest version on PyPI. Three flaws are published for these versions, and PyPI has no fixed version yet:

| Package | Flaw | Needs | In this app |
|---|---|---|---|
| Pillow 13.0.0 | CVE-2026-137940, low, fixed in 13.1.0 | ImageMath division on a crafted picture | ImageMath is not used |
| Qt 6.12.1 | CVE-2026-124650, medium, fixed in 6.12.2 | loading a crafted font file | no font files are loaded |
| Qt 6.12.1 | CVE-2026-124632, low, fixed in 6.12.2 | loading a crafted font file | no font files are loaded |

`pip-audit` knows only the first one. Qt's own list is at https://www.qt.io/security-advisories. Update when 13.1.0 and 6.12.2 are out.

## Final review before the first release (1.0.0)

Fixed, each with a test that failed first:

- Two items of one tab with the same name and price: the list cannot tell which was sold, so the next look at the tab now
  corrects it. Before, the wrong one could be marked as sold, which could later lead to a wrong tab label.
- Removing the last open tab in the window ends the recording on the bar and over the game too.
- A copy after a lost calibration, the bar after a smaller game window, a solved key conflict on the Help page, a chosen item
  that disappears or is filtered out, and a copied text with an endless number.

Left as they are:

- "Set a new starting point" is not stored. The question says to press the check key before closing the app.
- `Intake._accept` is long. Random tests cover its present form, so it was not split right before the release.
- No automatic build on GitHub: the tests need Windows text recognition, which was not tried on GitHub's machines.

## 1.0.1: large items

- Replaces the border rule of task 4. The game draws its grid over every item, so a line that looks like a border proves nothing. Slots
  are joined when art crosses a line, and joined slots are completed to a rectangle. Cost if wrong: an item is split or joined, visible
  as a wrong red outline.
- Art on both sides of an unbroken line also joins two slots, only one above the other. Measured on all pictures: 0 px between two
  items, 6 px or more in a staff, limit 4. Side by side two items can touch (3 px), so the rule is not used there.

## 1.0.2: the first F10 after changing the tab

- The mouse on the open tab's own name no longer pauses. Cost if wrong: none known, a click there opens no other tab.
- The game's tab list beside the grid pauses like the tab strip. Cost: moving the mouse across it also pauses while it is open.
- The mouse may rest on an empty slot while the key is pressed, because only items have a popup. Anything that does hide slots is still
  refused by the reader.

## 1.1.0: price changes, payout and small helpers

- After a check or a finished recording the recorder stays active for 2 minutes, only for prices. Still one clipboard reading per Ctrl+C.
  Cost if wrong: a copy is refused, never a wrong record, because the item must be equal apart from its price.
- A payout marks sales and keeps no second list, so totals cannot disagree with the Sales page. Undo takes back the last one.
- Sales with `HOVER` or `UNKNOWN` are never counted, only mentioned. Sales listed at the starting point count only with a guild label.
- The split is in whole orbs of each currency. No rates, because that would need the internet.
- The reminder appears only when the game comes back to the front. It uses the time of the last complete check, no screen reading.
- Left out: the usual time until a sale, setting the tab of an `UNKNOWN` sale by hand, names of the people who share.
- Text is 17 px instead of 13, on the bar 15, because the owner's monitor shows 2560x1440 without scaling. The price list beside the game
  has a fixed free space, so its column "As of" moved to the chosen item. The bar keeps its size and shows words from a width of 715.
- Payout notes cover only sales since the last payout, so a yellow line always means something new. The exception is a paid sale that is no
  longer labelled as guild: it stays, because money may have been paid twice. Nothing is corrected automatically.
- The file in the old format is kept once as `data-version-1.json`. Cost: one more file in the data folder.
- The reminder counts from when the last complete check began at the top of the list, not from its last key press.

## 1.2.0: keys and sizes

- Six fixed sizes instead of a free number: every one is tested for cut-off text. Cost: no size in between.
- Window, price list and bar have separate sizes, because the last two stand over the game and have little room.
- Above 100 % the price list hides the slot column, so that item names stay whole. The slot is shown for the chosen item.
- A key that is in use is swapped instead of refused. No key can be switched off: reading needs a key press, and without the key for
  Hide the bar could not be brought back.
- The mouse wheel never changes a setting, because scrolling the page did that by accident.
- The app decides if a copy can count before it reads the clipboard. Off an item or with a moving mouse nothing is read. Cost: a second
  Ctrl+C on the same item within 1.1 seconds is ignored, because it cannot be told from a held key.
- Equal sales are counted by the scrollbar only if there are too many for one page. Otherwise the app asks to scroll a little, because a
  sale that arrives meanwhile moves the list by one row. Cost: one more key press now and then.

## After 1.2.0: the latest key counts

- The owner's wish: a key ends what another key started, also if its own reading is then refused. Before, F7 was refused during a
  recording, and F8 on a finished tab left Record all running (replaces that final ruling above). Cost: pressing F10 after F7 or F8 starts
  a new full recording. To finish the tabs that are left, F7 in each of them is enough.
- F10 during F8 goes on with the tab and keeps its green items, because Record all includes it.
- Without a running recording every item with details is green, also after a cancelled one. Before, F7 after a cancelled F8 still asked
  for the whole tab. Cost: items that F8 should have confirmed are no longer marked.
- After a refused key no copy counts until a tab was read again, also if the same recording goes on. Before, a check or recording went on
  in the background, and an item of the stash could be recorded for the tab. Cost: one more key press if the mouse was on the grid.
- After a cancelled F8, one more case is red: an item whose text F8 found in another slot of that tab. It may have traded places with a
  lookalike, and believing both slots gave a wrong tab label.
- An item that left is a moved one only if its copy elsewhere was *first* recorded after it was last seen. Before, recording an identical
  item again in another tab of the group hid a sale. Left: if the first tab was not looked at in between, a sale looks like a move.
- Left: the "sold?" marks that F8 shows are gone if F7 cancels it. The price list still has them.
