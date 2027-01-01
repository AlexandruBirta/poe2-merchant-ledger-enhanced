"""Adding the visible rows of Sales History to the stored sales, without duplicates.

Stored sales form unbroken stretches, newest first. Between two stretches sales are missing (gap_below).
A page is accepted only if its place among the stretches is certain.
"""

from collections.abc import Iterable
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
        self._run_ends: int | None = None  # the last sale of a stretch, if another item was seen below it

    def start_again(self) -> None:
        """The next check sets a new starting point. Sales already stored are kept."""
        self._baseline_next = True
        self.started_at = None

    def add(self, page: HistoryPage, now: datetime) -> IntakeResult:
        nothing = (None,) * len(page.rows)
        if page.filtered:
            return IntakeResult(nothing, "filtered", "Clear the search box first", 0)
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
            above = stretches[places[0][0] - 1]
            if any(_maybe(page.rows[:n], above[-n:]) for n in range(1, min(len(above), -places[0][1]) + 1)):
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
        end = len(stretch) - len(rows)  # the place at which both lists end together
        whole = page.at_top and page.at_end
        if page.at_end and end <= 0 and (whole or len(stretch) < OVERLAP):
            if (_maybe if whole else _nearly)(rows[-end:], stretch):
                return end
        if len(stretch) < OVERLAP and (page.at_top or number > 0):
            return None  # one or two equal rows elsewhere are chance
        needed = min(OVERLAP, len(rows), len(stretch))
        for at in range(needed - len(rows), len(stretch) - needed + 1):
            if page.at_top and number == 0 and at > 0:
                break
            pairs = [(rows[n], stretch[n + at]) for n in range(len(rows)) if 0 <= n + at < len(stretch)]
            equal = sum(_same(r, s) for r, s in pairs)
            if equal == len(pairs):
                found.append(at)
            elif equal >= OVERLAP and equal >= 0.6 * len(pairs) and not _one_kind(r for r, s in pairs if _same(r, s)):
                close.append((at, pairs))
        if len(found) > 1 and number == 0:
            found = [at for at in found if self._measured(page, at)] or found
        sure = [at for at in found if self._is_sure(page, stretch, number, at)]
        if found and not sure:
            if any(at >= 0 for at in found):
                raise _Unclear  # equal sales at the top edge: how many were scrolled past is unknown
            return None  # equal sales at the bottom edge: the next page will show where the run ends
        found = sure
        longest = max((min(len(rows) + min(at, 0), len(stretch) - max(at, 0)) for at in found), default=0)
        close = [(at, pairs) for at, pairs in close if sum(_same(r, s) for r, s in pairs) > longest]
        if close:
            found = [at for at, pairs in close if _is_misread(pairs, page.at_end and at == end)]
            if not found:
                raise _Unclear
        if len(found) > 1:
            raise _Unclear
        return found[0] if found else None

    def _is_sure(self, page: HistoryPage, stretch: list[Sale], number: int, at: int) -> bool:
        """Equal sales in a row that run over an edge of the page prove nothing: there may be more of them."""
        rows, first, end = page.rows, max(0, -at), min(len(page.rows), len(stretch) - at)
        if not _one_kind(rows[first:end]):
            return True
        if page.at_end and len(stretch) - at == len(rows):
            return True  # both lists end here
        ends_here = end < len(rows) and not _same(rows[end], rows[first])
        if ends_here and (at < 0 or stretch[-1].id == self._run_ends):
            return True
        if at < 0:
            return False
        return number == 0 and self._measured(page, at) and _long_run(rows, stretch, at)

    def _with_neighbour(self, page: HistoryPage, stretches: list[list[Sale]], places: list[tuple[int, int]]) -> list:
        """Two different rows are enough to join stretches if the rest of the page already fits exactly."""
        rows, end = page.rows, len(page.rows) - 2
        differ = end > 0 and not _same(rows[-1], rows[-2])
        reaches = page.at_end or len(stretches[0]) >= OVERLAP if stretches else False
        if not places and page.at_top and reaches and differ and _equal(rows[-2:], stretches[0][:2]):
            return [(0, -end)]
        if len(places) != 1:
            return places
        number, at = places[0]
        if number > 0 and at <= -2 and _equal(rows[:2], stretches[number - 1][-2:]) and not _same(rows[0], rows[1]):
            return [(number - 1, len(stretches[number - 1]) - 2), places[0]]
        for n in range(min(-at, len(stretches[number - 1])) if number > 0 else 0, OVERLAP - 1, -1):
            if _joined(rows[:n], stretches[number - 1][-n:]) and not _one_kind(rows[:n]):
                return [(number - 1, len(stretches[number - 1]) - n), places[0]]
        if (differ or page.at_end) and number + 1 < len(stretches) and 0 < len(stretches[number]) - at <= end:
            if _equal(rows[-2:], stretches[number + 1][:2]):
                return [places[0], (number + 1, -end)]
        return self._by_scrollbar(page, stretches, number, at) or places

    def _by_scrollbar(self, page: HistoryPage, stretches: list[list[Sale]], number: int, at: int) -> list | None:
        """More equal sales in a row than fit on a page: only the scrollbar tells how many there are."""
        top, above = stretches[0], round(page.offset)
        if number != 1 or at >= 0 or not self._measured(page, above) or above > len(top):
            return None
        fits = _equal(page.rows[: len(top) - above], top[above:]) and _long_run(page.rows, top, above)
        return [(0, above), (1, at)] if fits else None

    def _measured(self, page: HistoryPage, at: int) -> bool:
        """Is the scrollbar precise enough? Its error grows with depth."""
        known = self.started_at is not None and not page.at_top
        return known and abs(at - page.offset) + 0.04 * page.offset < 0.6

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
        last = len(page.rows) if joined else self._usable(page, stretches, number, at)
        above, below = [], []
        run_ends = 0 < last < len(page.rows) and not _same(page.rows[last - 1], page.rows[last])
        known = {sale.id: sale for sale in self.store.data.sales}
        for n in range(len(page.rows)):
            if ids[n] is not None:
                sale = known[ids[n]]
                sale.price = sale.price or page.rows[n].price
                continue
            if n >= last:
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
        self._run_ends = stretch[-1].id if run_ends and ids[last - 1] == stretch[-1].id else None
        closed_by_end = page.at_end and reaches_end and gap and not joined
        stretch[-1].gap_below = gap and not joined and not closed_by_end
        if joined:
            stretch += stretches.pop(number + 1)
        self._baseline_next = False
        self.store.data.sales = [sale for part in stretches for sale in part]
        self.store.save()
        return self._result(tuple(ids), number, stretch, closed_by_end, page.at_end)

    def _usable(self, page: HistoryPage, stretches: list[list[Sale]], number: int, at: int) -> int:
        """Leaves out last rows that may be the first ones of the next stretch. The next page tells."""
        count = len(page.rows)
        if number + 1 == len(stretches):
            return count
        below = stretches[number + 1]
        most = min(len(below), count - max(0, len(stretches[number]) - at), count - 1)
        return count - next((n for n in range(most, 0, -1) if _maybe(page.rows[-n:], below[:n])), 0)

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

        if self.started_at is None:
            return result("not_top", TO_TOP)
        if number > 0:
            return result("skipped", SKIPPED)
        if stretch[-1].gap_below and not stretch[-1].baseline:
            return result("more", f"{self._new_count} new sales read. Keep scrolling")
        known = any(s.first_seen < self.started_at for s in stretch)
        if known and not closed:
            return result("reached", "All new sales read")
        if at_end:
            return result("end", "All listed sales read")
        return result("end", "Starting point set. Sales from now on count as new")


def _same(a: Row | Sale, b: Row | Sale) -> bool:
    """A price that could not be read fits every price."""
    return _same_name(a, b) and (a.price == b.price or a.price is None or b.price is None)


def _same_name(a: Row | Sale, b: Row | Sale) -> bool:
    """The end of a name that is cut off is not always read the same."""
    one, two = canonical(a.name), canonical(b.name)
    return one == two or ((a.maybe_cut or b.maybe_cut) and (one.startswith(two) or two.startswith(one)))


def _one_kind(rows: Iterable[Row]) -> bool:
    first, *rest = rows
    return all(_same(first, r) for r in rest)


def _long_run(rows: tuple[Row, ...], sales: list[Sale], at: int) -> bool:
    """Are there too many equal sales in a row for one page? A shorter run must be seen as a whole instead.

    The scrollbar alone may be wrong by one: a sale that arrives while scrolling moves the whole list.
    """
    start = next((n for n in range(len(sales), 0, -1) if not _same(rows[0], sales[n - 1])), 0)
    end = at + next((n for n, row in enumerate(rows) if not _same(rows[0], row)), len(rows))
    return end - start >= len(rows) - 1


def _equal(rows: tuple[Row, ...], sales: list[Sale]) -> bool:
    return len(rows) == len(sales) and all(_same(r, s) for r, s in zip(rows, sales, strict=True))


def _similar_name(row: Row, sale: Sale) -> bool:
    """The names differ at most by a misread letter or two."""
    return _same_name(row, sale) or SequenceMatcher(None, canonical(row.name), canonical(sale.name)).ratio() >= 0.8


def _nearly(rows: tuple[Row, ...], sales: list[Sale]) -> bool:
    """The same sales, if at most one row was misread."""
    pairs = list(zip(rows, sales, strict=True))
    wrong = [(r, s) for r, s in pairs if not _same(r, s)]
    if len(wrong) != 1:
        return not wrong
    proof = len(rows) >= OVERLAP and not _one_kind(r for r, s in pairs if _same(r, s))
    return proof or _similar_name(*wrong[0])


def _joined(rows: tuple[Row, ...], sales: list[Sale]) -> bool:
    """Nearly the same, and with few rows the one that differs must at least look like a misread."""
    return _nearly(rows, sales) and (len(rows) > OVERLAP or all(map(_similar_name, rows, sales)))


def _maybe(rows: tuple[Row, ...], sales: list[Sale]) -> bool:
    """Could these be the same sales? Good enough for leaving rows to the next page, not for joining."""
    return _nearly(rows, sales) or all(_similar_name(r, s) for r, s in zip(rows, sales, strict=True))


def _is_misread(pairs: list[tuple[Row, Sale]], ends_together: bool) -> bool:
    """Is this the right place although some rows differ? One wrong price needs more proof than wrong letters."""
    wrong = [(r, s) for r, s in pairs if not _same(r, s)]
    if all(_similar_name(r, s) and (r.price == s.price or None in (r.price, s.price)) for r, s in wrong):
        return True
    return len(wrong) == 1 and (ends_together or len(pairs) > 2 * OVERLAP)
