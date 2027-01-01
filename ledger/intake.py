"""Adding the visible rows of Sales History to the stored sales, without duplicates.

Stored sales form unbroken stretches, newest first. Between two stretches sales are missing (gap_below).
A page is accepted only if its place among the stretches is certain.
"""

from dataclasses import dataclass
from datetime import datetime
from difflib import SequenceMatcher

from ledger.history import HistoryPage, Row
from ledger.items import canonical
from ledger.store import Sale, Store

OVERLAP = 3
TO_TOP = "Scroll to the top first"
SKIPPED = "Rows were skipped. Scroll up a little"


@dataclass(frozen=True)
class IntakeResult:
    sale_ids: tuple[int | None, ...]  # one per row
    status: str  # more, reached, end, skipped, not_top, ambiguous or filtered
    message: str
    new_count: int


class _Unclear(Exception):
    """The page fits in several places, or almost fits."""


class Intake:
    def __init__(self, store: Store):
        self.store = store
        self.started_at: datetime | None = None  # last time the list was read from its top
        self._new_count = 0
        self._finished = True
        self._baseline_next = False

    def start_again(self, now: datetime) -> None:
        """The next check sets a new starting point. Sales already stored are kept."""
        self._baseline_next = True
        self.started_at = None

    def add(self, page: HistoryPage, now: datetime) -> IntakeResult:
        nothing = (None,) * len(page.rows)
        if page.filtered:
            return IntakeResult(nothing, "filtered", "Clear the search box first", 0)
        unread = next((r for r in page.rows if r.price is None), None)
        if unread:
            return self._refuse(nothing, f"Price not readable: {unread.name}. Scroll a little, press again")
        stretches = self._stretches()
        try:
            places = self._places(page, stretches)
        except _Unclear:
            return self._refuse(nothing, "Could not tell these rows apart. Scroll a little, press again")
        if not places and not page.at_top:
            return self._not_connected(nothing)
        if places and places[0][0] == 0 and places[0][1] < 0 and not page.at_top:
            return IntakeResult(self._ids(page, stretches, places), "not_top", TO_TOP, self._new_count)
        if len(places) == 1 and places[0][1] < 0 and places[0][0] > 0:
            if _equal(page.rows[:1], stretches[places[0][0] - 1][-1:]):
                return IntakeResult(self._ids(page, stretches, places), "skipped", SKIPPED, self._new_count)
        if page.at_top:
            if self._finished:
                self._new_count, self._finished = 0, False
            self.started_at = now
        return self._accept(page, stretches, places, now)

    def _refuse(self, ids: tuple, message: str) -> IntakeResult:
        return IntakeResult(ids, "ambiguous", message, self._new_count)

    def _not_connected(self, ids: tuple) -> IntakeResult:
        if self.started_at is None:
            return IntakeResult(ids, "not_top", TO_TOP, self._new_count)
        return IntakeResult(ids, "skipped", SKIPPED, self._new_count)

    def _stretches(self) -> list[list[Sale]]:
        stretches: list[list[Sale]] = [[]]
        for sale in self.store.data.sales:
            stretches[-1].append(sale)
            if sale.gap_below:
                stretches.append([])
        return [s for s in stretches if s]

    # Where the page belongs

    def _places(self, page: HistoryPage, stretches: list[list[Sale]]) -> list[tuple[int, int]]:
        """Stretch number and position of the page's first row in it, for each stretch the page touches."""
        places = []
        for number, stretch in enumerate(stretches):
            at = self._place(page, stretch, number)
            if at is not None:
                places.append((number, at))
        places = self._with_neighbour(page, stretches, places)
        if len(places) > 2 or (len(places) == 2 and not self._joins(page, stretches, places)):
            raise _Unclear
        if page.at_top and places and places[0][0] != 0:
            raise _Unclear  # newer stored sales would have vanished from the list
        return places

    def _place(self, page: HistoryPage, stretch: list[Sale], number: int) -> int | None:
        rows, found, close = page.rows, [], []
        needed = min(OVERLAP, len(rows), len(stretch))
        for at in range(needed - len(rows), len(stretch) - needed + 1):
            if page.at_top and number == 0 and at > 0:
                break
            pairs = [(rows[n], stretch[n + at]) for n in range(len(rows)) if 0 <= n + at < len(stretch)]
            equal = sum(_key(r) == _key(s) for r, s in pairs)
            if equal == len(pairs):
                found.append(at)
            elif equal >= OVERLAP and equal >= 0.6 * len(pairs):
                close.append((at, pairs))
        if len(found) > 1 and number == 0 and self.started_at and not page.at_top:
            # Equal sales in a row: the scrollbar tells which ones, if it is precise enough. Its error grows with depth.
            found = [at for at in found if abs(at - page.offset) + 0.04 * page.offset < 0.6] or found
        if not found and close:
            found = [at for at, pairs in close if all(_similar(r, s) for r, s in pairs)]
            if not found:
                raise _Unclear
        if len(found) > 1:
            raise _Unclear
        return found[0] if found else None

    def _with_neighbour(self, page: HistoryPage, stretches: list[list[Sale]], places: list[tuple[int, int]]) -> list:
        """Two equal rows are enough to join stretches if the rest of the page already fits exactly."""
        rows, end = page.rows, len(page.rows) - 2
        if not places and page.at_top and stretches and end > 0 and _equal(rows[-2:], stretches[0][:2]):
            return [(0, -end)]
        if len(places) != 1:
            return places
        number, at = places[0]
        if number > 0 and at <= -2 and _equal(rows[:2], stretches[number - 1][-2:]):
            return [(number - 1, len(stretches[number - 1]) - 2), places[0]]
        if number + 1 < len(stretches) and 0 < len(stretches[number]) - at <= end:
            if _equal(rows[-2:], stretches[number + 1][:2]):
                return [places[0], (number + 1, -end)]
        return places

    def _joins(self, page: HistoryPage, stretches: list[list[Sale]], places: list[tuple[int, int]]) -> bool:
        (upper, at), (lower, below) = places
        return lower == upper + 1 and len(stretches[upper]) - at <= -below

    def _ids(self, page: HistoryPage, stretches: list[list[Sale]], places: list[tuple[int, int]]) -> tuple:
        ids: list[int | None] = [None] * len(page.rows)
        for number, at in places:
            for n in range(len(ids)):
                if 0 <= n + at < len(stretches[number]):
                    ids[n] = stretches[number][n + at].id
        return tuple(ids)

    # Adding it

    def _accept(self, page, stretches, places, now: datetime) -> IntakeResult:
        baseline = not stretches or self._baseline_next
        ids = list(self._ids(page, stretches, places))
        if not places:
            stretches.insert(0, [])
            if len(stretches) > 1:
                places = [(0, 0)]
        number, at = places[0] if places else (0, 0)
        stretch, joined = stretches[number], len(places) == 2
        last = len(page.rows)
        if not joined and number + 1 < len(stretches) and _equal(page.rows[-1:], stretches[number + 1][:1]):
            last -= 1  # probably the first row of the next stretch. The next page will tell
        above, below = [], []
        for n in range(len(page.rows)):
            if ids[n] is not None or n >= last:
                continue
            # Everything older than the starting point belongs to it.
            older = baseline or (n + at >= len(stretch) and bool(stretch) and stretch[-1].baseline)
            sale = self._sale(page.rows[n], older, now, len(above) + len(below))
            ids[n] = sale.id
            (above if n + at < 0 else below).append(sale)
            self._new_count += not older
        gap = stretch[-1].gap_below if stretch else len(stretches) > 1
        reaches_end = at + last >= len(stretch)
        if stretch:
            stretch[-1].gap_below = False
        stretch[:0] = above
        stretch += below
        closed_by_end = page.at_end and reaches_end and gap and not joined
        stretch[-1].gap_below = gap and not joined and not closed_by_end
        if joined:
            stretch += stretches.pop(number + 1)
        self._baseline_next = False
        self.store.data.sales = [sale for part in stretches for sale in part]
        self.store.save()
        return self._result(tuple(ids), number, stretch, closed_by_end, page.at_end)

    def _sale(self, row: Row, baseline: bool, now: datetime, already: int) -> Sale:
        return Sale(
            id=self.store.next_id() + already,
            name=row.name,
            maybe_cut=row.maybe_cut,
            price=row.price,
            baseline=baseline,
            gap_below=False,
            first_seen=now,
            label="UNKNOWN",
            group=None,
            item_id=None,
            reason="Not compared yet",
            confirmed=False,
            final=False,
        )

    def _result(self, ids: tuple, number: int, stretch: list[Sale], closed: bool, at_end: bool) -> IntakeResult:
        def result(status: str, message: str) -> IntakeResult:
            self._finished = status in ("reached", "end")
            return IntakeResult(ids, status, message, self._new_count)

        if number > 0:
            return result("skipped", SKIPPED)
        if stretch[-1].gap_below and not stretch[-1].baseline:
            return result("more", f"{self._new_count} new sales read. Keep scrolling")
        known = any(self.started_at is None or s.first_seen < self.started_at for s in stretch)
        if known and not closed:
            return result("reached", "All new sales read")
        if at_end:
            return result("end", "All listed sales read")
        return result("end", "Starting point set. Sales from now on count as new")


def _key(row: Row | Sale) -> tuple:
    return canonical(row.name), row.price


def _equal(rows: tuple[Row, ...], sales: list[Sale]) -> bool:
    return len(rows) == len(sales) and all(_key(r) == _key(s) for r, s in zip(rows, sales, strict=True))


def _similar(row: Row, sale: Sale) -> bool:
    """Same price, and the name differs at most by a misread letter or two."""
    a, b = canonical(row.name), canonical(sale.name)
    return row.price == sale.price and SequenceMatcher(None, a, b).ratio() >= 0.8
