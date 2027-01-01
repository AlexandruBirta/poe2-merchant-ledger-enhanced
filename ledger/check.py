"""Live check: what does the app read on this screen?   python -m ledger.check

Each F7 press in the game takes one picture and saves it with a copy that shows what was found.
"""

import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QWidget

from ledger import tabs, win
from ledger.history import read_history
from ledger.layout import BAR_AREA, PRICES_AREA, calibrate, expected_layout, rect_to_window, to_reference, to_window
from ledger.ocr import ReadError

OUTPUT = Path("check-output")


def report(window: Image.Image) -> tuple[list[str], Image.Image]:
    lines, drawn = [f"window {window.width} x {window.height}"], window.copy()
    draw = ImageDraw.Draw(drawn)
    layout = expected_layout(window.width, window.height)
    try:
        layout = calibrate(window)
        lines.append(f"grid at {layout.grid_x:.1f}, {layout.grid_y:.1f}, slot {layout.pitch:.2f}")
        reading = tabs.read_tab(to_reference(window, layout), layout.empty_slot)
        lines.append(f"{reading.name}: {len(reading.items)} items. Tabs: {', '.join(t.name for t in reading.strip)}")
        for item in reading.items:
            x, y = tabs.GRID_X + item.col * tabs.PITCH, tabs.GRID_Y + item.row * tabs.PITCH
            box = (*to_window(layout, x, y), *to_window(layout, x + item.w * tabs.PITCH, y + item.h * tabs.PITCH))
            draw.rectangle(box, outline="#E03131", width=2)
    except ReadError as error:
        lines.append(f"merchant: {error}")
    try:
        page = read_history(to_reference(window, layout))
        lines.append(f"{len(page.rows)} sales, about {page.offset:.2f} above, top {page.at_top}, end {page.at_end}")
        for row in page.rows:
            price = f"{row.price.amount} {row.price.currency}" if row.price else "price not readable"
            lines.append(f"  {row.name}{'...' if row.maybe_cut else ''} | {price}")
            draw.rectangle((*to_window(layout, 1004, row.y), *to_window(layout, row.name_right, row.y + 18)))
    except ReadError as error:
        lines.append(f"history: {error}")
    for area in (BAR_AREA, PRICES_AREA):
        box = rect_to_window(layout, area)
        draw.rectangle((box.x, box.y, box.x + box.w, box.y + box.h), outline="#40C057")
    return lines, drawn


def main() -> int:
    app = QApplication(sys.argv)
    flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
    test_window = QWidget(None, flags | Qt.WindowType.WindowDoesNotAcceptFocus)
    test_window.setStyleSheet("background: #E03131")
    keys = win.Hotkeys()

    def follow_game() -> None:
        game = win.find_game()
        keys.set_active(game is not None)
        test_window.setVisible(game is not None)
        if game:
            scaling = test_window.devicePixelRatioF()
            x, y = win.to_screen(game, 100, 500)
            test_window.setGeometry(*(round(win.to_logical(v, scaling)) for v in (x, y, 300, 300)))

    def read(_action: str) -> None:
        game = win.find_game()
        if game is None:
            return
        picture = win.capture(game, [test_window])
        lines, drawn = report(picture)
        OUTPUT.mkdir(exist_ok=True)
        name = f"{datetime.now():%H-%M-%S}"
        picture.save(OUTPUT / f"{name}.png")
        drawn.save(OUTPUT / f"{name}-found.png")
        (OUTPUT / f"{name}.txt").write_text("\n".join(lines), "utf-8")
        print("\n".join(lines), flush=True)

    keys.problem.connect(lambda _, text: text and print(text, flush=True))
    keys.pressed.connect(read)
    keys.bind("check", "F7")
    timer = QTimer()
    timer.timeout.connect(follow_game)
    timer.start(250)
    print(f"Go to the game and press F7. A red square shows that the check runs. Results: {OUTPUT.resolve()}")
    print("Close this window to stop.", flush=True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
