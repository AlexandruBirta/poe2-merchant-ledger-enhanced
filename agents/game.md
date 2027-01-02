# The game: measured facts

Everything was measured on the owner's screenshots in `docs/reference/` (2560x1440, English, Windowed Fullscreen, HDR off). Constants are
at the top of `tabs.py`, `history.py` and `layout.py`. Measure again before you change one.

## Merchant tab

- Grid of 12 x 12 slots, first slot at (23, 216), 70 px each. Items are up to 2 x 4 slots.
- The grid border is green for solo tabs and purple for guild tabs. Tab names must be `Solo #` or `Guild #`, numbers rising from left
  to right. The owner named the tabs this way for this app.
- Empty slots all look the same (difference below 1.5). Items stand on a coloured background, a popup does not. That is how a covered
  grid is refused. Grey art can hide that background: a robe left 37% of a slot's edge coloured, but only 44% was dark grey. So a slot
  with 20 to 40% colour is refused only if more than half of its edge is dark grey. Simulated popups gave no more wrong readings.
- The game draws its grid lines over **every** slot, also inside one big item. An unbroken line therefore proves nothing. Only art that
  crosses a line joins two slots (`BORDER_MIN` 0.92, `CROSSING_MIN` 4), and items are always rectangles, which adds corners without art.
- A dark staff is as bright as the line and does not break it, so the reader also looks for art on both sides of a line across. Not for
  lines between items side by side: those can touch. A thin handle can also lie exactly on the line between two columns.
- Two items above each other can nearly touch, so art counts as crossing only directly beside the line. Items side by side can have
  different backgrounds (red and blue), so each side is compared with its own. `test_any_arrangement_of_real_items` shuffles real items:
  before this was added, about 12% of densely filled tabs were read wrongly.
- The game's list of all tabs can stay open beside the grid (x 917 to 1037, from y 170, 31.5 px a row). A red arrow marks the open tab.
  A click there opens another tab, so the mouse there pauses the recording, as in the strip. Only the open tab's own name does not.
- Equal icons do not mean equal items. Only the copied text does.
- **Highlight Items** or a brightness change makes every icon differ. This is refused, otherwise a whole tab would look sold.

## Sales History

- Newest sale on top, about 11 rows visible, 93.65 px apart. The list probably keeps about 100 sales (estimate).
- It shows only name and price. The stats appear in the hover popup. **Ctrl+C does not work there.**
- Long names are cut with `...`, so a cut name matches as a beginning (`maybe_cut`).
- Names can repeat, also those of rare items.
- The scrollbar tells top, end and roughly how many rows are above. Its error grows with depth (about 4%).
- A popup darkens the list and can hide rows or the scrollbar. Hidden rows must never look like a shorter list.
- The list and the merchant tab can be open at the same time.

## Copied item text

- Ctrl+C on an item in the merchant tab gives a text that starts with `Item Class:` and ends with `Note: ~b/o 10 chaos`.
- Modifier headings (`{ Prefix Modifier ... }`) must be there, otherwise the item is refused. The Help page suggests Ctrl+Alt+C.
- Known currencies in notes: chaos, exalted, divine. Others become "no price".
- Windows often reports one Ctrl+C several times. Notices within 150 ms are ignored without reading the clipboard again.
- Windows repeats a held key, first after 0.25 to 1 second. So for 1.1 seconds (`HELD`) the same item is not read twice. Not covered: keys
  held while the mouse moves on to other items. Not known if the game copies again then.

## OCR

- Windows OCR needs English installed. It runs in one worker thread, because it cannot be awaited on Qt's thread.
- One pass misses words. Names, labels and amounts are read from separate crops, and amounts several times until the results agree.
- Do not "improve" a reader without running all picture tests. A change that helps one picture often breaks another.

## GGG's rules (read on 1 January 2027)

Source: https://www.pathofexile.com/developer/docs. Read it again before adding any ability.

- Screen or clipboard may be read only once per manual key press. Therefore a click on the bar only names the key.
- The user must be aware of what is read and what for. The Home page says it: keep that text complete.
- No automated input that affects the game, no contact with the game's process or files.
- The notice "This product isn't affiliated with or endorsed by Grinding Gear Games in any way." must stay in the app and the README.
- GGG has not approved the app. Never write that it is approved, allowed or "safe from bans".
- Not settled by GGG: whether the game's own Ctrl+C counts as a manual key press. The app assumes that it does.
