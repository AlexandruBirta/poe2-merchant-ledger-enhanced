# ☑️ Try it by hand

About 15 minutes. The automatic tests cannot press keys in the real game, so these steps need a person. Use your real
merchant. The app only looks, it never clicks or types.

**Before:** game in English, 2560 x 1440, Windowed Fullscreen, HDR off. Tabs named `Solo 1`, `Guild 1` and so on.

### 1. Start
- [ ] Double-click `install.bat`. It ends with `Done`.
- [ ] Double-click `start.bat`. The window opens on **Home**, the icon is beside the Windows clock.
- [ ] Click into the game, then look at **Help** in the window. Every line has a ✓.

### 2. Starting point
- [ ] Open Sales History, scroll to the top, press **F7**. The bar says `Starting point set`.
- [ ] The bar covers nothing you need in the game.

### 3. Record a tab with few items
- [ ] Open the tab, mouse off the items, press **F10**. Every item has a red frame that fits exactly. Empty slots have none.
- [ ] Open a tab with large weapons and staves, press **F10**. Each has one frame around the whole item.
- [ ] Click a tab and press **F10** with the mouse still on its name. The red frames stay.
- [ ] Open the game's tab list beside the grid, move the mouse over another tab in it. The bar says `Paused`.
- [ ] Point at a red item, press **Ctrl+C**. It turns green.
- [ ] Hold **Ctrl+C** on a red item for two seconds. It turns green once, and nothing else happens.
- [ ] Press **Ctrl+C** with the mouse beside the grid. The bar asks for an item, and nothing is recorded.
- [ ] Copy the rest. The bar shows the tab as complete and names what is left.
- [ ] Press **F8** in the same tab. Everything is red again. Press **F7**: the recording ends, and everything is green.
- [ ] Press **F10**, then **F8**. Only **Record tab** is lit on the bar. Click it to stop.

### 4. Prices
- [ ] Press **F11**. Names and prices are right. Press **F11** again, the list closes.
- [ ] Drag the list to another monitor, close and open it. It comes back there.

### 5. A sale (use a real one, or wait for the next)
- [ ] Open Sales History, press **F7**. The new sale has the right tab beside its name.
- [ ] Is a row marked `HOVER`? Point at it, press **F7** while the labels are visible. It gets a tab or says why not.
- [ ] Open the tab it was sold from, press **F7**. The empty slot shows the old price.

### 6. Price, payout, reminder (new in 1.1.0)
- [ ] Change one price in the game, press **F7** in that tab, copy the item. The bar says `new price ...`, **F11** shows it.
- [ ] Press **F7** in a tab, then click another tab. The green frames vanish, and a copy there changes nothing.
- [ ] Window → **Payout**: the total fits your guild sales. **Copy report** and paste it somewhere.
- [ ] **Mark as paid out**, then **Undo last payout**. The total is back.
- [ ] Set the reminder to 1 hour in **Settings**. An hour after a check, Alt+Tab out and back: the bar reminds you once.
- [ ] Turn on **Start together with Windows** and sign in again. Only the icon appears.

### 7. Keys and sizes (new in 1.2.0)
- [ ] **Settings**: give **Check** the key F8. **Record tab** gets F7. Both work in the game, and the bar shows them. Then **Reset keys**.
- [ ] Press **Ctrl +** and **Ctrl -** in the window. Text, menu and tables grow and shrink, nothing is cut off.
- [ ] Set the price list to 125 % and press **F11** in the game. It covers no more of the game than before.
- [ ] Quit and start again. Keys and sizes are still the same.

### 8. Around it
- [ ] **F3** hides everything and brings it back.
- [ ] Alt+Tab to another program: nothing stays on top of it. Back in the game it returns.
- [ ] In **Settings**, change a colour. The example and the next recording use it.
- [ ] Right-click the icon → **Quit**, start again. Tabs, prices and sales are still there.

### Something is wrong?
Write down the time, the step, the text on the bar and the key you pressed. **Help** → `Last key` also says why a tab was not read. Then quit the app, run
`.venv\Scripts\python -m ledger.check` in this folder and press **F7** on the same screen. The pictures in `check-output`
show what the app read. They show your whole game screen, so look at them before you share them.
