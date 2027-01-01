"""Image to text lines, using the text recognition built into Windows."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cache

from PIL import Image
from winrt.windows.globalization import Language
from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter

# Windows refuses to wait for a result on the thread that draws the windows.
_worker = ThreadPoolExecutor(1, "ocr")


class ReadError(Exception):
    """The picture could not be read. The message is shown to the user."""


class PanelNotOpen(ReadError):
    """The panel is not on the screen at all."""


@dataclass(frozen=True)
class Line:
    text: str
    x: int
    y: int
    right: int
    bottom: int
    words: tuple[tuple[str, int], ...] = ()  # each word with its left edge


def available() -> bool:
    return _worker.submit(_engine).result() is not None


def read_lines(image: Image.Image, zoom: int = 2) -> list[Line]:
    """All text lines, sorted from top to bottom, then left to right."""
    return _worker.submit(_read, image, zoom).result()


@cache
def _engine() -> OcrEngine | None:
    return OcrEngine.try_create_from_language(Language("en-US")) or OcrEngine.try_create_from_language(Language("en"))


def _read(image: Image.Image, zoom: int) -> list[Line]:
    engine = _engine()
    if engine is None:
        raise ReadError("Install the English language pack in Windows Settings")
    large = image.convert("RGBA").resize((image.width * zoom, image.height * zoom), Image.Resampling.BICUBIC)
    writer = DataWriter()
    writer.write_bytes(large.tobytes("raw", "BGRA"))
    bitmap = SoftwareBitmap.create_copy_from_buffer(
        writer.detach_buffer(), BitmapPixelFormat.BGRA8, large.width, large.height
    )
    lines = []
    for line in engine.recognize_async(bitmap).get().lines:
        words = list(line.words)
        boxes = [word.bounding_rect for word in words]
        lines.append(
            Line(
                line.text,
                round(min(b.x for b in boxes) / zoom),
                round(min(b.y for b in boxes) / zoom),
                round(max(b.x + b.width for b in boxes) / zoom),
                round(max(b.y + b.height for b in boxes) / zoom),
                tuple((w.text, round(b.x / zoom)) for w, b in zip(words, boxes, strict=True)),
            )
        )
    return sorted(lines, key=lambda found: (found.y, found.x))
