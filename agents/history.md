# What was done, and what is open

## State

Version 1.2.0, 1 January 2027. 981 tests, clean on Python 3.12 and 3.14. 1.0.2 was the last version used in the real game. A full recording of ten tabs worked in the real game,
and the saved data was checked: no gaps, overlaps or wrong sizes. The first new sale got the right label by name
and price (F7). Not yet confirmed in the game: settling a `HOVER` row of a new sale, and everything new in 1.1.0 and 1.2.0.

## How it got here

1. **Idea:** tell solo and guild sales apart. Rejected: GGG's API and the trade site (no account access, no data leaving the PC), a
   database, simulated input, reading item text on hover alone (breaks "one reading per key press").
2. **Iteration 1:** record with Ctrl+C, read Sales History by OCR, pair by name and price, settle the rest with the hover popup.
3. **Second review:** tolerance for misread rows, removed tabs, damaged files, new window with a sidebar.
4. **Final review:** equal offers in one tab, polished window, unused code removed, short README.
5. **First real use (1.0.1, 1.0.2):** large weapons and staves, the first F10 after changing the tab, the game's tab list.
6. **Daily use (1.1.0):** new price with one copy, payout page, reminder, days listed, sales as a table, start with Windows, larger text.
7. **Comfort (1.2.0):** sizes for window and price list, keys that swap, reset keys, problems shown beside the key.

Wishes of the owner that shaped it: red until copied, then green; each new recording starts red; success only when all items are green;
works without setup for 2560x1440; default look that can be changed; everything as simple as possible.

## Bugs worth remembering

| Bug | Lesson |
|---|---|
| One misread row stored sales twice and blocked later checks | Compare rows with tolerance, and let doubtful rows wait for the next page |
| Items of a removed tab were deleted although they had sold | Keep them as candidates until the next full check |
| Hovering after scrolling settled another sale | Compare the scrollbar before trusting old row places |
| Of two equal offers the wrong one was marked as sold, later a wrong tab was named | The tab shows which one left |
| A sold item came back when a lookalike was put in its slot | Check if the place is taken before correcting a pairing |
| Dark popups looked like empty slots and faked sales | Refuse what is not clearly an item or clearly empty |
| A copied text with 20,000 digits blocked the app for seconds | Patterns on copied text need a fixed start (`(?<![\d.])`) |
| Tabs with large weapons were refused with "Move the mouse off the grid", and a 1x4 staff became 1x3 and 1x1 (1.0.1) | Early pictures had only small items. An unbroken grid line is no proof of a border |
| F10 seemed to do nothing: with the mouse still on the clicked tab name, the frames vanished after 20 ms (1.0.2) | The open tab's own name cannot open another tab |
| The game's tab list beside the grid did not pause the recording, so a copy could go to the tab before (1.0.2) | Look for every way to open another tab |
| A weapon with a thin handle between two columns was cut in half (1.0.2) | Slot edges were skipped on both sides, which left a blind strip |
| The log did not say why a key press recorded nothing (1.0.2) | Log every refusal with its message |
| A sale found while the question "Mark as paid out?" was open would have been marked too (1.1.0, found before release) | Act on what was shown, not on the data of now |
| A sale that was paid out could lose its guild label later, and the page said "not included" (1.1.0, found in review) | Money that moved needs its own note |
| "Press the key again" led nowhere for an item that looks like the one before it (1.1.0, found in review) | Follow every advice once yourself |
| One Ctrl+C was read several times | Ignore repeated notices before reading |
| A held Ctrl+C was read twice and could confirm a second equal item by itself (1.2.0, found before release) | Windows repeats held keys |
| A sale that arrived while scrolling through equal sales was stored once too often (1.2.0, found with simulated players) | The scrollbar alone proves nothing for a few equal rows. Ask to scroll instead |
| A tab with a grey robe was refused with "Move the mouse off the grid", wherever the mouse was (after 1.2.0) | Grey art can cover the coloured background. Look at what covers it, not only at how much is left |
| A red item beside a blue one, with two others below, was refused with the same message (after 1.2.0) | Two refused tabs in one day: shuffle real items instead of waiting for the next picture |
| After a refused key the check before it went on, and a stash item could be recorded for the tab (found in review after 1.2.0) | What a key replaces must end even if the key fails |
| Recording one of two identical items again hid the sale of the other (found in review after 1.2.0) | "Recorded again" is not "appeared" |

## Known limits, left on purpose

- A never recorded item with the same name and price as a recorded one can get a wrong label.
- Identical items in two tabs of one group: if one sells before its tab was looked at again, its sale can get the other tab's name.
- Equal items in solo and guild tabs cannot be told apart. The same holds if an item moved between them and sold before a full check.
- Nine or more equal sales in a row may leave a check unfinished. The app says so.
- Other sizes than 2560x1440 are scaled and refused if the result is unclear. They are not tested with real pictures.
- "Set a new starting point" is lost if the app closes before the next check. "Mark as not sold" has no undo.
- With about 5,000 items a copy takes about half a second to save.
- No automatic build on GitHub: it is unknown whether its Windows machines have text recognition.

- Other ways to change the tab, such as keys or the mouse wheel over the grid, would not pause the recording. Not known if the game has any.
- An item is still split if no art at all crosses into one of its rows or columns. None seen so far.

## Open

- [ ] A `HOVER` row in the real game (`TODO.md`, part 5) and the rest of the hand test, then fix the readers with the new pictures as tests
- [ ] Try 1.1.0 and 1.2.0 in the real game (`TODO.md`, parts 6 and 7)
- [ ] Update Pillow to 13.1.0 and Qt to 6.12.2 when they are out
