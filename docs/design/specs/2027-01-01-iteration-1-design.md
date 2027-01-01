# PoE2 Merchant Ledger, iteration 1: design

Date: 2027-01-01. Status: awaiting approval. No code written.
This is what gets built first. Where it differs from `2027-01-01-merchant-ledger-design.md`, this document wins; that one
keeps the background, the GGG rules (section 3) and the rejected approaches (section 4).

## 1. What it does

Record which item is in which merchant tab. Later, show next to each Sales History row which tab the item came from.

## 2. The user's six requirements

| # | Requirement | Design |
|---|---|---|
| 1 | Record press draws red borders around items not scanned yet | As asked, with two flows: current tab and all tabs. A new recording turns **every** item red again |
| 2 | Hovering identifies name, stats and tab | Hover **and press Ctrl+C**. Reading on hover alone would break GGG's rule of one read per manual key press |
| 3 | The tab finishes by itself when no red border is left | As asked; recorded items turn green. A recording is complete only when every occupied slot is green |
| 4 | Tabs are learned from recording; a new recording overwrites the tab | As asked, with no setup: names `Solo #` and `Guild #` are read from the screen and give tab and group. Items no longer there leave the tab but are remembered until their sale is found, otherwise a sale could never be matched |
| 5 | Each tab is known with items and prices; keeping it current is the user's job | As asked, shown in the app window. The button **Show recorded prices** lists them. Without history, items missing from their slots become assumed sales |
| 6 | "Check history" matches name and price with the recorded data | As asked, on its own key and button. If items in different tabs fit equally, the row shows HOVER and the stats decide |

Also decided: no API, no network code, no database. Data is one local JSON file. Python 3.12: the app only works for a
moment after a key press, so a faster language would bring nothing noticeable, and Python is already installed.

## 3. Use

Five keys, each with a button on the bar. All can be changed.

| Default key | Button | Does |
|---|---|---|
| **F7** | Check | Reads Sales History, settles a HOVER row, or quick-checks the open tab |
| **F8** | Record tab | Starts or continues a full recording of the open tab |
| **F10** | Record all | Starts or continues a full recording of every tab |
| **F11** | Prices | Opens or closes the list of recorded prices (section 3.5) |
| **F3** | Overlay | Shows or hides the overlay and the bar |

F5 and F6 are not used. F9 is avoided because Exiled Exchange 2 presets it to send `/exit`, which leaves the character. F1 and F2
are presets of other PoE tools, and Windows reserves F12 for debuggers. The keys work only while the game is in front,
so they stay free for other programs. While the game is in front, it does not receive them; if one is needed in the
game, assign another here. If a key is taken by another program, the bar shows it in red with a tooltip.

**Key or button:** a key press reads the screen at once. Clicking Check, Record tab or Record all only selects the
action and shows `Press F8`, because GGG's rule names a manual *key press*. Overlay and Prices work fully by click.

Each key press that reads takes one picture. Whenever Sales History is visible, its sales are settled first.

| Open in the game | F7 does |
|---|---|
| Sales History | Labels the visible rows |
| Sales History, mouse on a HOVER row | Reads the popup and settles that row |
| Merchant tab | **Quick check:** marks slots that became empty with the recorded price, and turns only new items red |
| Merchant tab while a recording runs | Leaves the recording alone and says which key continues it |

F3 turns the overlay back on with the bar only. Grid and labels return with the next read, because the game may have
changed meanwhile.

### The bar

Inspired by ChaosRecipeEnhancer's minified tracker: one slim row of round buttons with small counters, always on top,
taking no focus from the game.

```text
 ::  (o) Record tab F8   (oo) Record all F10   (v) Check F7   (=) Prices F11   (<>) F3  |  Guild 3  27/28 [#######- ]
 ::  (o)  (oo)  (v)  (=)  (<>)  27/28                                                       narrow: icons only
```

- **Modern dark look:** panel `#16181D` at 92% opacity, 12 px rounded corners, buttons `#23262E`, text `#E8EAED`, soft
  hover highlight. The running recording's button glows in the red colour and turns green when complete.
- **Counters:** items left on Record tab, tabs left on Record all.
- **Resizable:** drag the lower right corner, 70% to 200%. In its default place it stops at the size that fits there. Made narrow, it shows icons only, with names and keys as
  tooltips. Move it with the handle on the left.
- **Defaults:** 100% size, in the empty strip below the merchant grid (section 3.6). Size and place are remembered;
  `Reset` restores them.
- It hides after 20 seconds without use, unless a recording runs, and returns with any of the five keys.
- The price list and the settings window use the same dark look and are resizable too.

### The correct routine

1. **Before leaving:** press F10 in each tab and record until every tab is green.
2. **When back:** open Sales History and press F7 down the list. If there is no history, skip this.
3. **Then:** press F7 once in each tab. Empty slots show what sold and for how much.
4. **After adding or repricing items:** press F8 in those tabs and record them again.

### Recording

1. Open the tab, keep the mouse off the grid, press F8 or F10. Items that disappeared since the last time are
   noted first (section 3.4). Then **every** item turns red, also those recorded before.
2. Hover over each red item and press Ctrl+C. It turns green with a tick once it is saved correctly. The bar shows
   `Guild 3: 27 of 28`.
3. The recording succeeds only when every occupied slot is green: `Guild 3 complete: 28 items`. Until then the tab is
   marked `not complete, 1 left` in the window.
   - **Current tab:** the flow ends.
   - **All tabs:** the tab's bar turns green. Open the next red tab and press F10.

Recording everything again also finds what pictures cannot show: another item with the same icon in the same slot counts
as the old one gone and a new one recorded, and a changed price is updated. Until an item is copied again, its old data
is kept, so an interrupted recording loses nothing. The same key continues where it stopped, also after a restart. Once
a recording is complete, the same key starts a new one and everything is red again.

**Look:** works without any setup and can be changed in the settings window with a live preview.

| Setting | Default | Choices |
|---|---|---|
| Style, for red and green separately | Border and fill | Border, fill, or both |
| To record | `#E03131` | Any colour |
| Recorded | `#40C057` with a small tick | Any colour, tick on or off |
| Fill opacity | 35% | 0 to 100% |
| Border width | 3 px | 1 to 8 px |
| Grid lines | On, 20% opacity | On or off |
| Labels in Sales History | Shown for 15 seconds | 5 to 60 seconds |

`Reset to defaults` restores everything.

**Tab bars (all tabs):** red is to do, yellow is current, green is done.

**Finishing by itself:** the names tell the app which tabs exist. If it has seen `Solo 7` and `Guild 3`, it expects Solo
1 to 7 and Guild 1 to 3, and lists the missing ones: `Left: Solo 1, Solo 2`. When none is left, the flow ends. A tab with
a higher number is added when it is first seen on the strip. A number that does not exist can be skipped in the window.

**Reading names:** each tab is enlarged and read on its own. A name counts only if it is `Solo` or `Guild` with a number, its
colour fits (green for Solo, purple for Guild), and the numbers in each group rise from left to right without repeats. It does
not matter whether Solo or Guild tabs come first. A tab cut off at the edge is ignored until it is scrolled into view. Otherwise
nothing is saved and the message names the problem, for example `Rename this tab to Solo # or Guild #`.
Renaming a tab later makes it a new tab for the app.

The user always changes tabs; the app never does. Clicking the active record button again stops the recording.
Ctrl+C on a green item updates it.

If the mouse enters the tab strip, the grid disappears and copies are refused until F8 or F10 is pressed again. This prevents saving
items to the wrong tab. The tab bars stay, except when the mouse is on a scroll arrow or the tab list. Only the mouse
position is watched. Switching tabs by keyboard or mouse wheel cannot be noticed, so press the key again after every change.

### 3.1 When an item counts as recorded

Each item has one place in one tab and is recorded there exactly once. Ctrl+C turns it green only if all of these hold:

- the copied text is a complete PoE2 item. Unidentified items count too; they simply have no stats
- the mouse is over an item of the open tab and has been on that same item for at least 0.1 seconds
- the item's size fits its type
- the text is not identical to another item in this tab. If it is, the app says so, and a second Ctrl+C on the same
  place confirms that there really are two

Otherwise it stays red and the reason is shown. Repeating Ctrl+C on the same place updates it and never adds a second
entry.

### 3.2 Checking sales, including long lists

1. Open Sales History, mouse off the list, press F7 at the top. Labels appear to the right of the item names.
2. Scroll down and press F7 again, leaving at least 3 rows from the previous screen visible. Repeat.
3. For rows marked HOVER, hover over the row and press F7.

The game shows about 11 sales at a time. GGG's list seems to hold about 100 (estimated from the scrollbar; other tools
also say 100), so reading all of it takes about 12 presses. Usually far fewer are needed: the app says when to stop.

| Message | Meaning |
|---|---|
| `24 new sales read. Keep scrolling` | Sales already known have not been reached yet |
| `All new sales read` | Known sales were reached. Nothing further down is new |
| `All listed sales read` | The end of the list was reached |
| `Rows were skipped. Scroll up a little` | The screen does not connect to the rows already read. Nothing is saved from it |
| `Scroll to the top first` | A check starts at the top, so no newer sale is missed |

- **Every screen is saved at once.** Stopping halfway loses nothing. The app remembers that older sales are missing below
  that point and keeps asking for them at the next check.
- **Older history:** scrolling further down than needed also works. Those rows are added and labelled as far as possible.
- **Kept for good:** once read, a sale stays in the local file even after GGG drops it from the list. A sale that
  leaves the list before it was ever read is lost, so check before about 100 sales have piled up.
- **Scrollbar:** its position shows top and end, and settles which rows are meant when many identical sales follow each
  other.
- While a check is unfinished, its labels are decided again after every screen, because older rows can change the count of
  equal sales. Once all new sales are read, tab labels are final and only a hover can change them.

### 3.3 How the local data stays current

The normal order is: record, a sale happens, check history, data refreshes.

| Event | Local data |
|---|---|
| Item recorded | Stored in its tab and place |
| Check history pairs it with a sale | It leaves the tab at once. The sale keeps its name, price, tab and group |
| Row shows HOVER or UNKNOWN | Nothing changes until the row is settled |
| Tab recorded again, same item copied | Price updated |
| Tab recorded again, different item copied in the same slot | The old one becomes an assumed sale, the new one is stored |
| Slot found empty or with another icon, by recording or quick check | It leaves the tab and becomes an **assumed sale** at its recorded price (section 3.4). The new item in its place is red |
| A hover corrects an earlier pairing | The wrongly paired item can be paired again; the right one is marked sold |

### 3.4 Sales without history: assumed sales

Every recorded item has its listing price from Ctrl+C. When a recording or quick check finds an item missing from
its place, the app notes it as **assumed sold**: item, stats, tab, group, listing price, and the time span between the two
recordings. This works even if Sales History was never opened or no longer lists the sale.

A missing item is not proof of a sale, so assumed and confirmed sales are always shown apart:

| What happens next | Status |
|---|---|
| A history row is paired with it | **Confirmed**, with the real sale price. It is never counted twice |
| The same item, apart from its price, is recorded in another place or tab | Moved, no sale |
| A complete history check made after it went missing shows no sale for it | **Not sold**, so it was taken out by hand |
| The user marks it `Not sold` in the window | Not sold |
| None of these | Stays assumed |

"Complete" means the check reached known sales. If it only reached the end of GGG's list, older sales may have dropped
off, so the item stays assumed. It also stays assumed while a HOVER row with its name is open.

Limits: an assumed price is the last recorded one. If the price was changed without a new Ctrl+C, it is out of date. An
item that was never recorded with Ctrl+C cannot become an assumed sale. Complete recordings prevent this; if a tab was not
complete, the app says how many such items vanished.

### 3.5 Show recorded prices

A window with one line per item, readable before anything sells:

```text
Tab      Slot        Item                       Price      Status
Guild 3  row 1, 4    Glyph Scar Sapphire        10 chaos   in tab
Guild 3  row 1, 7    Ventor's Gamble Gold Ring   5 exalted  sold? slot empty at 18:45
Solo 5   row 2, 2    Bramble Shard Emerald       5 divine   sold (history)
```

- Filter by tab, group and status; sort by any column. Clicking an item shows its stats.
- Sums per currency for solo and guild, separately for `in tab`, `sold (history)` and `sold?`.
- Lines with `sold?` can be marked `Not sold`.
- Tabs that are not complete are named at the top, because their list may miss items.
- The list uses saved data only. It shows slots as of the last recording or quick check, with that time.

### 3.6 Placement, readability and calibration

**Nothing covers the game's own elements.** Places are in pixels of the user's 2560x1440 game window.

| Element | Place | Why it is free |
|---|---|---|
| Bar | Strip below the merchant grid, x 60-865, y 1064-1136 | Empty and dark in all three full screenshots; right of the chat icon, above `Highlight Items` |
| Messages and progress | Inside the bar | No separate pop-ups |
| Tab bars | 6 px on the top edge of each tab, above the name | Names stay visible |
| Red and green | Exactly on the item's slots | Required; the icon stays visible through the fill |
| Price on a sold slot | Inside the empty slot, amount and currency on two lines | The slot is empty |
| Sales labels | Right end of the name line, or the price line if the name is long | Never over name or price |
| Price list | On the game's monitor, between merchant and inventory panel, x 890-1570, y 130-1150 | Free while Sales History is closed |

**Price list placement:**

- It opens on the monitor the game is on, and can be dragged to any other monitor and resized. Place and size are remembered.
- **Reset:** if the monitors differ from those at the time it was dragged (number, resolution, arrangement or scaling), it returns to its
  default place and size. This is checked when the list opens and when the game comes to the front, so monitors that only
  sleep and wake do not reset it. `Reset` does the same by hand. The bar's place follows the same rule.
- Sales History uses the same space. The list opens there only because the user asked for it, and it closes by itself when a key
  press reads a panel that it covers. Dragged to another monitor, it stays open.
- It never takes the keyboard from the game. On the game's monitor it hides together with the overlay when the game is not in
  front; on another monitor it stays visible.

**The app never reads its own drawings.** Its windows on the game's monitor disappear for the moment of the picture, then return.

**Readable:** white label text has a contrast of at least 4.5 to 1 (purple 7.0, green 5.4, amber 5.8). Text is at least
13 px at reference size and grows with the game window. Everything is drawn in real screen pixels, so Windows display
scaling does not blur or shift it.

**Target setup** (from the user's settings and PC, 2027-01-01). This is what must work without any configuration:

| Setting | Value | Effect |
|---|---|---|
| Window resolution | 2560 x 1440 | Slots are 70 px; no scaling needed |
| Mode | Windowed Fullscreen | The overlay can be shown above the game |
| Renderer | Vulkan | Other overlays such as Exiled Exchange 2 already work on this setup |
| DLSS Performance, dynamic resolution | On | Text and slots were read correctly in screenshots taken like this |
| HDR | Off | Colours are read as they are. With HDR on, calibration is expected to fail and says so |
| UI brightness | +0.0 | Changing it needs a new calibration, which is automatic |
| Windows scaling | 100% | Game and overlay pixels are the same |
| Monitors | Main 2560x1440, portrait on the left, 2560x1440 on the right | The price list opens on the main one, where the game is |

All checks pass on the full-screen screenshot: 50 of 50 items, all 6 fully visible tab names, all 12 names and 11 prices in
Sales History, and a free strip for the bar.

**Calibration is automatic.** The first key press that sees a merchant tab at a new window size:

1. finds the four lines of the grid border and computes the exact position and size of the slots
2. finds the sales rows, if visible, by their `SOLD:` and `FOR:` texts
3. learns how an empty slot looks at this size
4. checks itself: all lines found, slots square and clearly empty or occupied, item borders clear

If all is well it is saved for that window size and the grid is shown once for 5 seconds as proof. Nothing has to be
set. Each later read checks the border again, so a shifted interface is noticed.

If a check fails, nothing is recorded and the settings window offers a manual page: drag two corners of the grid and
see the result on the captured picture. If item borders are not clear at that size, the app says that this size is not supported
yet, because wrong item outlines would mean wrong records.

Tested so far: the user's own size. Simulated smaller and larger sizes kept empty and occupied slots apart, but item borders
became unclear. Other sizes therefore need real screenshots before they can be called supported.

### 3.7 Starting, quitting and finding problems

- **Tray icon** with Open, Recorded prices, Open data folder and Quit. Starting the app a second time only brings up the first one.
- **First start:** the window shows three steps: set the game to Windowed Fullscreen and name the tabs, press F7 once in Sales
  History, press F10 in each tab. Each step is ticked when done.
- **Status page** for "nothing happens": game found, each key free or taken, English text recognition installed, calibration
  result, last key press and its result, last Ctrl+C and its result. Each failed line says what to do.
- **Log file**, local, at most 3 files of 1 MB. It holds errors and results, never item names, prices or copied text.

## 4. Labels

Candidates are recorded items, not yet tied to a sale, with the row's name (or its visible beginning) and price.

| Situation | Label |
|---|---|
| All candidates are in one tab, and there are at least as many as matching new sales | Tab name; purple for guild, green for solo |
| Candidates are in different tabs, or there are fewer than matching sales | HOVER |
| The name was recorded, but with another price | HOVER |
| The name was never recorded | UNKNOWN |
| The row was already there at the first check, and a recorded item has its name | HOVER, because it may have sold before recording began |
| The row was already there at the first check, no recorded item has its name | UNKNOWN |

After a hover, all stats must agree exactly:

| Items that agree | Label |
|---|---|
| All in one tab | Tab name, with a check mark |
| Different tabs, all guild or all solo | `GUILD` or `SOLO` |
| Both guild and solo, or none | UNKNOWN |

Hovering a labelled row checks it again and corrects it. Labels are remembered and keep their tab name and group.

**Limit:** with name and price alone, a label can be wrong if an item that was never recorded sells under the same name
and price as a recorded one. Recording every new item, or hovering, prevents it.

## 5. What was learned from trusted PoE tools

Source code and guides read on 2027-01-01. Ideas only; the one thing taken over is a set of item texts from Exiled Exchange 2 (MIT
licence) as test data.

| Tool | Taken over | Done differently |
|---|---|---|
| Exiled Exchange 2, a fork of Awakened PoE Trade | Keys active only while the game is in front; a taken or doubled key is reported; tray icon; single instance; readable log; "nothing happens" help; names its only official download place | No simulated key presses, no keyboard hook, no network, no self-update |
| Exile-UI | Reads the screen only on key press; states that GGG has not approved it | |
| ChaosRecipeEnhancer (GPL v3) | Click-through 12x12 grid, filled highlights, coloured tab headers, tab-by-tab progress, minified bar | No API, no hooks, no code taken |

**Why this app can be trusted:** it runs as readable source code, with no unknown `.exe`. Every library has a fixed version and
checksum. An automatic test fails if network, memory, hook or simulated input functions ever enter the code. It needs no
administrator rights and never updates itself.

## 6. Not in iteration 1

CSV export, currency conversion, manual correction of labels, review list. They come next and use the same data file.

## 7. Rules compliance

- Follows GGG's published rules for apps that read the screen or clipboard, as read on 2027-01-01: one read per manual
  key press, the user knows what is read, nothing is sent to the game.
- GGG staff wrote on 2024-08-13 that they do not encourage third-party tools, cannot guarantee that a tool is or stays allowed, and
  named programs that automate play or do more than one action per key press
  ([forum](https://www.pathofexile.com/forum/view-thread/3552928/filter-account-type/staff)). This app performs no action in the game.
- The app's guide and window state: `This product isn't affiliated with or endorsed by Grinding Gear Games in any way.`
- Not approved by GGG. Nobody but GGG can guarantee an outcome, and GGG may change its rules.
- GGG's Terms also contain a broad clause against "automated software or bots". The developer rules specifically allow
  screen and clipboard reading under the conditions above, which is what this design relies on. GGG support can confirm.
