# 📒 PoE2 Merchant Ledger Enhanced

**Which merchant tab did that sale come from?** 🤔

Path of Exile 2 shows *what* you sold, but not *from which tab*. That is a problem if you sell your own items and your
guild's items side by side. This small Windows app remembers what is in each merchant tab and writes the answer beside
every sale.

![Recording a tab and labelled sales](docs/images/overlay.png)

<sub>Example: the app's drawings on a screenshot. Left: recording a tab. Right: labels in Sales History.</sub>

- 🏷️ **Labels every sale** with its tab: 🟣 `Guild 3`, 🟢 `Solo 5`
- 🟥🟩 **Shows what is left to record:** red items turn green once they are saved
- 💰 **Remembers every price** and adds up what solo and guild tabs earned
- 🤝 **Shows what you owe your guild** since the last payout, with a report to paste into your chat
- 🔒 **Stays on your PC:** no account, no login, no internet connection

> ✅ **Version 1.2.0.** Recording ten tabs and labelling a real sale worked in the real game at 2560 x 1440. So far only tested
> automatically: the payout page, one-copy price changes, the reminder, and the new key and size settings.

**Contents:** [Before you start](#-before-you-start) · [Install](#-install) · [First use](#-first-use) ·
[Every day](#-every-day) · [Payout](#-pay-your-guild) · [Keys](#-keys) · [Text size](#-text-too-small-or-too-large) · [Labels](#-what-the-labels-mean) ·
[Help](#-something-does-not-work) · [Privacy](#-privacy) · [GGG's rules](#-gggs-rules)

---

## ✅ Before you start

| You need | Details |
|---|---|
| 🪟 Windows 10 or 11 | English must be installed as a language (for text recognition) |
| 🐍 Python 3.14, 64-bit | [Download](https://www.python.org/downloads/windows/). 3.12 works too, but no longer gets Windows installers |
| 🎮 The game | In English, 2560 x 1440, **Windowed Fullscreen**, HDR off |
| 📛 Tab names | `Solo 1`, `Solo 2`, ... for your items, `Guild 1`, `Guild 2`, ... for guild items. Each name only once |

---

## 🚀 Install

1. 🐍 Install **Python 3.14**.
2. 📥 On this page, click the green **Code** button → **Download ZIP**, then unpack it.
3. 📦 Double-click **`install.bat`** and wait for `Done`. Only this step needs the internet.
4. ▶️ Double-click **`start.bat`**. The window opens, and a small icon appears beside the Windows clock.

Closing the window keeps the app running. To end it, right-click the icon → **Quit**.

🔄 **Update:** quit the app, unpack the new version over the old folder and run `install.bat` again. Your data is stored
elsewhere and is kept. If you come from 1.0.2, it is converted once. The app keeps the old file as `data-version-1.json`
in the data folder, because older versions cannot read the new one.

🪟 **Start with Windows:** turn it on in **Settings**. Only the small icon appears then. Turn it off before you
delete this folder, and turn it on again after you move it.

---

## 🏁 First use

The app's **Home** page shows your next step all the time.

![The Home page](docs/images/window.png)

1. 🕐 **Set the starting point.** In the game, open **Sales History**, scroll to the top and press **F7**.
   Everything listed now counts as old.
2. 🔴 **Record a tab.** Open a merchant tab, move the mouse off the items and press **F10**. Every item turns red.
   The mouse may stay on the name of the tab you just opened.
3. 🟢 **Copy the items.** Point at a red item and press **Ctrl+C**. It turns green. Do this until no red is left.
4. ➡️ **Go on.** Open the next tab and press **F10** again, until the app says that all tabs are recorded.

🎉 Done. New sales can now be labelled.

---

## 🔁 Every day

1. 📜 Open **Sales History** and press **F7**. The labels appear.
2. ⬇️ More new sales below? Scroll down, but keep at least 3 rows you have already read visible. Press **F7** again until it
   says `All new sales read`.
3. ❓ A row says `HOVER`? Point at it so that the item pops up, then press **F7** while the labels are still there.
4. 🔍 Open each merchant tab and press **F7** once. Empty slots show what was there and its price.
5. ➕ **Added items?** Press **F7** in that tab. Only the new items are red. Copy them. If a new item looks exactly like the one that
   was in its slot before, the app cannot see the difference: press **F8** and copy the tab again.
6. 💱 **Changed a price?** Press **F7** in that tab and copy just that item. The bar says `new price 7 chaos`.
   This works for 2 minutes after the key press or the last copy.

⏰ If your sales were not checked for 8 hours, the bar reminds you when you come back to the game. Change the time or turn it
off in **Settings**.

> ⚠️ After switching tabs, always press the key again. The app cannot see that another tab is open. It pauses when the mouse
> touches another tab name, above the grid or in the game's tab list beside it.

---

## 🤝 Pay your guild

Open the app's window → **Payout**. It shows what the guild tabs earned since the last payout, in total and for each tab.

![The Payout page](docs/images/payout.png)

1. 👥 **Split between:** enter how many people share, and see what each one gets. Only whole orbs are split, the rest is shown
   as left over. Currencies are never converted.
2. 📋 **Copy report**, then paste it into your chat. Tick **List every item** to add each sale.
3. 💸 Hand over the orbs in the game yourself, then click **Mark as paid out**. The next payout starts at zero.

Wrong click? **Undo last payout** takes it back. A yellow line tells you if new sales are missing from the total,
for example because their tab is not known, or if a sale you already paid out turned out not to be a guild sale.

📊 Want your own statistics? **Sales** → **Copy as table**, then paste it into a spreadsheet. **Items** shows how long each item
has been listed.

---

## 🎹 Keys

![The bar](docs/images/bar.png)

| Key | What it does |
|---|---|
| **F7** Check | Labels sales, settles a `HOVER` row, or checks the open tab |
| **F8** Record tab | Records the open tab |
| **F10** Record all | Records all tabs, one after the other |
| **F11** Prices | Shows or hides the list of recorded prices |
| **F3** Hide | Hides or shows everything |

The keys work only while the game is in front. Change them in **Settings**: click a field and press the new key.

- 🥇 **The latest key counts.** **F7** or **F8** ends a recording that another key started. Everything copied is kept, and **F7** then
  shows only new items in red. **F10** during **F8** goes on with that tab and adds the others. **F11** and **F3** end nothing.
  If a key is refused, for example with `Move the mouse off the grid`, copies count again after the next key press that works.
- 🔁 **Key already used by another button?** The two swap their keys.
- 🔴 **Key used by another program?** The field says so. Choose another one.
- ↩️ **Reset keys** brings back the keys in the table above.
- ✅ Allowed are F1 to F24, and Ctrl, Alt or Shift together with a letter, a digit or an F key.

---

## 🔍 Text too small or too large?

![The Settings page](docs/images/settings.png)

| What | Where to change it |
|---|---|
| 🪟 The app's window | **Settings** → **Size of this window**, 80 to 150 %. Or press **Ctrl +** and **Ctrl -** in the window, **Ctrl 0** is normal |
| 💰 The price list (F11) | **Settings** → **Size of the price list**, 80 to 125 %. It keeps its place, so above 100 % it shows the slot only for the item you choose |
| 🎮 The bar over the game | **Settings** → **Size of the bar**, or drag its lower right corner |

Everything changes at once and is remembered. Colours and borders of the items are in **Settings** too.

<details>
<summary>🖱️ More about the bar and the price list</summary>

- Clicking **Check** or **Record** on the bar only tells you which key to press, because GGG's rules ask for a manual key
  press. Clicking a running recording stops it.
- Drag the bar by its left edge, resize it at its lower right corner. Double-click it to open the window.
- A message ends with `...`? Put the mouse on the bar to read all of it.
- When nothing is being recorded, the bar hides after 20 seconds without use. Any of the keys brings it back.
- Choose an item in the price list to see its stats and when it was last seen.
- The price list can stand on any monitor. If your monitors change, it returns to its normal place.

</details>

---

## 🔖 What the labels mean

| Label | Meaning | What to do |
|---|---|---|
| 🟣 `Guild 3` / 🟢 `Solo 5` | Name and price fit only this tab | Nothing |
| `Guild 3 ✓` | The item's stats were compared and all agree | Nothing |
| 🟣 `GUILD ✓` / 🟢 `SOLO ✓` | Equal items in several tabs of the same group | Nothing |
| 🟠 `HOVER` | More than one tab is possible, or the price differs | Point at the row, press F7 |
| 🟠 `UNKNOWN` | No matching item was recorded before the sale | Record items before they sell |

The app says `HOVER` or `UNKNOWN` instead of guessing. In the price list, `sold?` means that the slot is empty, but no sale
was found yet. Did you take the item out yourself? Choose **Mark as not sold**.

<details>
<summary>⚠️ What the app cannot do</summary>

- 📝 **An item that was never recorded cannot be labelled.** If it has the same name and price as a recorded one, the label
  can even be wrong. Record new items, or hover over the row to be sure.
- 👯 **Identical items** (same name, price and stats) in a solo *and* a guild tab cannot be told apart by anyone. The app
  then says `HOVER` or `UNKNOWN`. The same happens if you move an item between solo and guild and it sells before the next
  full check.
- 🪞 **Identical items in two tabs of the same kind**, for example Guild 1 and Guild 2: the sale can get the name of the other tab if
  the first tab was not checked in between. Solo or guild is still right.
- 💱 **A changed price** is only known after you copy the item again.
- 🔂 **Nine or more equal sales in a row** (same name and price) can be more than one screen shows. The check may then not
  finish. The app says so.
- 📜 **The game's list is limited**, probably to about 100 sales. Check before that many pile up.
- 🕳️ **The starting point needs at least one sale** in the list. No sales yet? Set it after your first one.

</details>

---

## 🩺 Something does not work?

Open the app's window → **Help**. Each line with a ✗ says what to do.

<details>
<summary>📋 All problems and solutions</summary>

| Problem | Solution |
|---|---|
| Keys do nothing | Click into the game. Set it to **Windowed Fullscreen**. If the game runs as administrator, run it normally |
| A key is shown in red | Another program uses it. Choose another in **Settings** |
| `Open a merchant tab first` | The whole tab must be visible. Turn HDR off |
| `Move the mouse off the grid` | An item popup hides part of the tab. Move the mouse away and press the key again |
| `Paused. When the tab is open, press the key again` | The mouse was on another tab name, in the row above the grid or in the game's tab list beside it. Press the key again in the tab you want to record |
| `Could not read the tab names` | Use only `Solo` or `Guild` with a number, rising from left to right |
| A sale shows `no price` | The price could not be read or its currency is unknown. Hover over the row and press F7 |
| `The items look darker or brighter than before` | Clear the game's **Highlight Items** box and press the key again |
| `Could not tell these rows apart` | Scroll a little so that different items are visible, then press F7 again |
| `Rows were skipped` | Scroll up until about 3 rows you have already read are visible |
| `The list was scrolled` | Press F7 with the mouse beside the list, then hover over the row and press F7 again |
| Ctrl+C does not turn an item green | Keep the mouse still on the item and press briefly, do not hold the keys. For a second try, wait a second |
| `Modifier details are missing` | Try Ctrl+Alt+C |
| Renamed or deleted a merchant tab | Window → **Items** → choose the old name → **This tab does not exist any more** |
| The frames do not fit | Window → **Help** → **Calibrate again** |
| `another item. Record this tab again` | The item in this slot is not the recorded one, but looks the same. Press **F8** and copy the red items |
| New league | Window → **Help** → **New league**. Old data is kept in a separate file |

</details>

<details>
<summary>🔬 Test tool: see exactly what the app reads</summary>

Quit the app, open a command prompt in this folder and run

```bat
.venv\Scripts\python -m ledger.check
```

Press **F7** in the game. Pictures with everything that was found are saved in the folder `check-output`. 👀 They show your
whole game screen, so look at them before you share them.

</details>

---

## 🔒 Privacy

- 🌐 The app has **no network code**. It never contacts GGG, a trade site or anyone else.
- 📸 Screen pictures are used in memory and never saved. Only the test tool above saves pictures.
- 📋 The clipboard is read only when you press Ctrl+C **with the mouse over an item of the open tab**, while the game is in front
  and a recording or check is running, or ended less than 2 minutes ago. If another program copies something at that very moment,
  the app reads that too, once. The app writes to the clipboard only when you click one of its copy buttons.
- 💾 Everything is stored in one folder on your PC: `%LOCALAPPDATA%\PoE2MerchantLedgerEnhanced`. The log in it contains no
  item names or prices.
- 🪟 **Start together with Windows** adds one entry to your own Windows start list, only if you tick it.
- 🗑️ **Uninstall:** turn off **Start together with Windows**, quit the app, then delete that folder and this one.

---

## 📏 GGG's rules

The app is built to follow [GGG's rules for third-party apps](https://www.pathofexile.com/developer/docs) as read on
**1 January 2027**:

| Rule | What the app does |
|---|---|
| Read the screen or clipboard only once per manual key press | ✅ One picture per key, one clipboard reading per Ctrl+C, also if you hold it on an item. Clicks and timers read neither |
| No automated input that affects the game | ✅ It never clicks, types or moves the mouse |
| Do not interact with the game or its files | ✅ It does not open the game's memory, files or network traffic |
| The user knows what is done with the data | ✅ The Home page says what is read. Nothing leaves your PC |
| No commercial use, no look of an official product | ✅ Free, with the notice below |

Between key presses the app only looks at the title and place of the window in front and at the mouse position. Automatic
tests check these points, and one of them runs the whole app and lists every connection, program, Windows call and file it uses.

❗ **GGG has not approved this app.** GGG does not approve third-party tools in general, and its rules can change, so you use
it at your own risk. GGG also does not say whether the game's own Ctrl+C counts as a "manual key press". The app assumes that
it does.

**This product isn't affiliated with or endorsed by Grinding Gear Games in any way.**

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
| Deciding | `recording.py`, `flow.py`, `intake.py`, `matching.py`, `prices.py`, `payout.py` |
| Windows | `win.py` (the only file that talks to Windows itself) |
| What you see | `overlay.py`, `bar.py`, `home.py`, `main_window.py`, `window.py`, `tray.py`, `theme.py` |
| Everything together | `app.py`, `__main__.py`, `store.py`, `settings.py`, `autostart.py` |

🛡️ `tests/test_safety.py` fails if network code, simulated input, hooks or memory access are ever added, or if the screen or
clipboard is read in a new place. The design and its decisions are in `docs/design`. What to try by hand before a
release is in [`TODO.md`](TODO.md).

---

## 🙏 Thanks

- [ChaosRecipeEnhancer](https://github.com/ChaosRecipeEnhancer/ChaosRecipeEnhancer) for the idea of a small bar. No code was copied.
- [Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2) for item text samples used in the tests (MIT licence).

---

## 📄 Licence

[MIT](LICENSE): you may use, change and share the code. The game pictures in `docs` and `ledger/assets/empty_slot.png` belong
to Grinding Gear Games and are not covered by it.
