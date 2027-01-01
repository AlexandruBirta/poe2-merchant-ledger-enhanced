# 📒 PoE2 Merchant Ledger Enhanced

**Which merchant tab did that sale come from?** 🤔

Path of Exile 2 shows *what* you sold, but not *from which tab*. If you sell your own items and your guild's items side by
side, that is a problem. This small Windows app remembers what is in each merchant tab and writes the answer beside every
sale.

![Recording a tab and labelled sales](docs/images/overlay.png)

<sub>Example: the app's drawings on a screenshot. Left: recording a tab. Right: labels in Sales History.</sub>

---

## ✨ What it does

- 🏷️ **Labels your sales** with the tab they came from: 🟣 `Guild 3`, 🟢 `Solo 5`
- 🟥🟩 **Shows what is left to record:** items start red and turn green once they are saved
- 💰 **Remembers every price**, so you can still see what sold and for how much without Sales History
- 📋 **Lists all recorded prices** with sums per currency, solo and guild apart
- 🧭 **Tells you the next step**, and how much came from solo and from guild tabs
- 🎨 **Customizable:** colours, frames, ticks, keys, bar size
- 🔒 **Stays on your PC:** no account, no login, no internet connection

![The Home page](docs/images/window.png)

---

## 🧰 What you need

| | |
|---|---|
| 🪟 **Windows** | 10 or 11 |
| 🐍 **Python** | 3.14, 64-bit. 3.12 works too, but has had no Windows updates since April 2025 ([download](https://www.python.org/downloads/windows/)) |
| 🎮 **Game** | English, **Windowed Fullscreen**, HDR off |
| 🖥️ **Resolution** | 2560 x 1440. The app refuses other sizes if it cannot read them safely |
| 🔤 **Windows language** | English installed as a language (for text recognition) |
| 📛 **Tab names** | `Solo 1`, `Solo 2`, ... for your items and `Guild 1`, `Guild 2`, ... for guild items |

---

## 🚀 Install

1. 🐍 Install **Python 3.14**.
2. 📥 Download this project: green **Code** button → **Download ZIP**, then unpack it.
3. 📦 Double-click **`install.bat`** and wait until it says `Done`. This is the only step that needs the internet.
4. ▶️ Double-click **`start.bat`**.

The window opens, and a small icon appears beside the Windows clock. Closing the window keeps the app running. To end it,
right-click the icon → **Quit**.

> 💡 The app needs no administrator rights. If the game runs as administrator, run the game normally instead.

---

## 🏁 First use

The **Home** page shows these steps too and ticks them off as you go.

1. 📛 **Name your merchant tabs** `Solo 1`, `Solo 2`, `Guild 1` and so on. Each name must be unique.
2. 🕐 **Set the starting point:** open **Sales History**, scroll to the top and press **F7** once. Sales already listed count as old.
3. 🔴 **Record your tabs:** open a merchant tab, move the mouse off the items and press **F10**. Everything turns red.
4. 🟢 **Hover over each red item and press Ctrl+C.** It turns green with a tick.
5. ➡️ When a tab is complete, open the next one and press **F10** again, until the app says all tabs are recorded.

🎉 From now on, new sales can be labelled.

---

## 🔁 Every day

**When you come back to the game:**

1. 📜 Open **Sales History** and press **F7**. Labels appear.
2. ⬇️ Scroll down, keep at least 3 old rows visible, press **F7** again. Repeat until it says `All new sales read`.
3. ❓ For a row marked `HOVER`: put the mouse on that row so the item pops up, then press **F7**. The labels must still be visible.
4. 🔍 Press **F7** once in each merchant tab. Empty slots show what was there and its price. Only new items are red.

**After adding items or changing prices:** press **F8** in that tab and record it again. 🔄

> ⚠️ After switching tabs, always press the key again. The app cannot see that another tab is open.

---

## ⌨️ Keys and the bar

![The bar](docs/images/bar.png)

| Key | Button | What it does |
|---|---|---|
| **F7** | ✅ Check | Labels sales, settles a `HOVER` row, or checks the open tab |
| **F8** | 🔴 Record tab | Records the open tab |
| **F10** | ⭕ Record all | Records all tabs, one after the other |
| **F11** | 📋 Prices | Shows or hides the list of recorded prices |
| **F3** | 👁️ Hide | Hides or shows everything |

- The keys work only while the game is in front. You can change them in **Settings**.
- Clicking **Check** or **Record** only tells you which key to press, because GGG's rules ask for a manual key press.
  Clicking a running recording stops it.
- Drag the bar by its left edge, resize it at its lower right corner. Double-click it to open the window.
- Is a message cut off with `...`? Put the mouse on the bar to read all of it.
- The bar hides after 20 seconds without use and returns with any of the keys.
- The price list can stand on any monitor. If your monitors change, it returns to its normal place.

---

## 🪟 The window

| Page | What you find there |
|---|---|
| 🏠 **Home** | What to do next, and what was sold from solo and guild tabs |
| 📦 **Items** | Your tabs, all recorded items and prices, with search |
| 💰 **Sales** | All sales with their tab and the reason, with filter and search |
| ⚙️ **Settings** | Keys, colours, frames, bar size |
| ❓ **Help** | Checks if everything works, calibration, new league |

---

## 🏷️ What the labels mean

| Label | Meaning | What to do |
|---|---|---|
| 🟣 `Guild 3` / 🟢 `Solo 5` | Name and price fit only this tab | Nothing |
| `Guild 3 ✓` | The item's stats were compared and all agree | Nothing |
| 🟣 `GUILD ✓` / 🟢 `SOLO ✓` | Equal items in several tabs of the same group | Nothing |
| 🟠 `HOVER` | More than one tab is possible, or the price differs | Hover over the row, press F7 |
| 🟠 `UNKNOWN` | No matching item was recorded before the sale | Record items before they sell |

The app prefers saying `HOVER` or `UNKNOWN` to guessing.

In the price list, `sold?` means the slot became empty, but no sale was found yet. Did you take the item out yourself? Choose
**Mark as not sold**.

---

## ⚠️ Good to know

- 🕳️ **No sales yet?** The starting point needs at least one sale in the list. Set it after your first one.
- 📝 **An item that was never recorded cannot be labelled.** If it has the same name and price as a recorded one, the label can even
  be wrong. Record new items, or hover over the row to be sure.
- 👯 **Identical items** (same name, price and stats) in a solo *and* a guild tab cannot be told apart by anyone.
  The app then says `HOVER` or `UNKNOWN`. The same happens if you move an item between solo and guild and it sells before the
  next full check.
- 💱 **Changed a price?** Record the tab again. The app only knows prices you copied.
- 🔂 **Nine or more equal sales in a row** (same name and price) can be more than one screen shows. The app then may not finish the
  check. It says so instead of guessing.
- 📜 The game's list is limited, probably to about 100 sales. Check before that many pile up.
- 🧪 **This is a first version.** It was built and tested with screenshots at 2560 x 1440. Compare the first labels with what you know.

---

## 🔒 Privacy and safety

- 🌐 The app has **no network code**. It never contacts GGG, a trade site or anyone else.
- 💾 Everything is stored in one folder on your PC: `%LOCALAPPDATA%\PoE2MerchantLedgerEnhanced`
  - `data.json` and its backup: tabs, items, sales
  - `settings.json`: your settings
  - `data-damaged.json`: only if a data file could not be read. The app then used its older copy and told you
  - `ledger.log`: errors and results, without item names or prices
- 📸 Screen pictures are used in memory and never saved. Only the separate test tool below saves pictures.
- 📋 The clipboard is read only when you press Ctrl+C while a recording or check is running and the game is in front.
- 🗑️ **Uninstall:** quit the app, delete this folder and the data folder above.

---

## 📏 GGG's rules

The app is built to follow [GGG's rules for third-party apps](https://www.pathofexile.com/developer/docs) as read on **1 January 2027**:

| Rule | What the app does |
|---|---|
| Read the screen or clipboard only once per manual key press | ✅ One picture per key, one clipboard reading per Ctrl+C. Clicks and timers read neither |
| No automated input that affects the game | ✅ It never clicks, types or moves the mouse |
| Do not interact with the game or its files | ✅ It does not open the game's memory, files or network traffic |
| The user knows what is done with the data | ✅ The Home page says what is read. Nothing leaves your PC |
| No commercial use, no look of an official product | ✅ Free, with the notice below |

If another program copies an item text while you record, the app reads that too, once.

Between key presses the app only looks at the title and place of the window in front and at the mouse position. Automatic
tests check these points.

❗ **GGG has not approved this app.** GGG does not approve third-party tools in general, and its rules can change. Nobody but
GGG can promise that a tool is allowed, so you use it at your own risk. GGG also does not say whether the
game's own Ctrl+C counts as "manual key press". The app assumes that it does.

**This product isn't affiliated with or endorsed by Grinding Gear Games in any way.**

---

## 🩺 Nothing happens?

Open the app's window → **Help**. Each line with a ✗ says what to do.

| Problem | Solution |
|---|---|
| Keys do nothing | Click into the game. Set it to **Windowed Fullscreen** |
| A key is shown in red | Another program uses it. Choose another in **Settings** |
| `Open a merchant tab first` | The whole tab must be visible. Turn HDR off |
| `Move the mouse off the grid` | An item popup hides part of the tab. Move the mouse away and press the key again |
| `Could not read the tab names` | Use only `Solo` or `Guild` with a number, rising from left to right |
| A sale shows `no price` | The price could not be read or its currency is unknown. Hover over the row and press F7 |
| `The items look darker or brighter than before` | Clear the game's **Highlight Items** box and press the key again |
| `Could not tell these rows apart` | Scroll a little so that different items are visible, then press F7 again |
| Renamed or deleted a merchant tab | Window → **Items** → choose the old name → **This tab does not exist any more** |
| `Rows were skipped` | Scroll up until about 3 rows you have already read are visible |
| `The list was scrolled` | Press F7 with the mouse beside the list, then hover over the row and press F7 again |
| `A recording is running` | Go on with the key shown, or click the lit button on the bar to stop |
| Ctrl+C does not turn an item green | Keep the mouse still on the item. The bar shows the reason |
| `Modifier details are missing` | Try Ctrl+Alt+C |
| The frames do not fit | Window → **Help** → **Calibrate again** |
| New league | Window → **Help** → **New league**. Old data is kept in a separate file |

**Test tool:** it shows exactly what the app reads on your screen. Quit the app, open a command prompt in this folder and run

```bat
.venv\Scripts\python -m ledger.check
```

Press **F7** in the game. Pictures with everything that was found are saved in the folder `check-output`. 👀 They show your whole
game screen, so look at them before you share them.

---

## 👩‍💻 For developers

```bat
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -n 8
.venv\Scripts\ruff check .
```

| Part | Files in `ledger/` |
|---|---|
| Reading pictures and text | `ocr.py`, `tabs.py`, `history.py`, `items.py`, `layout.py` |
| Deciding | `recording.py`, `flow.py`, `intake.py`, `matching.py`, `prices.py` |
| Windows | `win.py` (the only file that talks to Windows itself) |
| What you see | `overlay.py`, `bar.py`, `home.py`, `main_window.py`, `window.py`, `tray.py`, `theme.py` |
| Everything together | `app.py`, `__main__.py`, `store.py`, `settings.py` |

`tests/test_safety.py` fails if network code, simulated input, hooks or memory access are ever added, or if the screen or
clipboard is read in a new place. 🛡️
The design and plan are in `docs/superpowers`.

---

## 🙏 Thanks

- [ChaosRecipeEnhancer](https://github.com/ChaosRecipeEnhancer/ChaosRecipeEnhancer) for the idea of a small bar. No code was copied.
- [Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2) for item text samples used in the tests (MIT licence).
