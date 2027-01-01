import json
import os
from decimal import Decimal

import pytest
from helpers import at, icon, item

from ledger.items import Price
from ledger.store import Round, Sale, Store, StoredItem, StoreError, Tab


def filled(path):
    store = Store(path)
    store.data.tabs.append(Tab(1, "Guild 3", "GUILD", at(0), False, False))
    place = {"tab_id": 1, "tab_name": "Guild 3", "group": "GUILD", "row": 0, "w": 1, "h": 1, "icon": icon(9)}
    times = {"last_seen": at(0), "gone_at": None, "state": "present"}
    store.data.items += [
        StoredItem(id=2, col=0, item=item(), recorded_at=at(1), **place, **times),
        StoredItem(id=3, col=1, item=None, recorded_at=None, **place, **times),
    ]
    price = Price(Decimal("1.5"), "Divine Orb")
    store.data.sales.append(
        Sale(4, "Glyph Scar Sapphire", False, price, False, True, at(2), "Guild 3", "GUILD", 2, "why", False, True)
    )
    store.data.round = Round("all", at(0))
    store.save()
    return store


def test_round_trip(tmp_path):
    store = filled(tmp_path / "data.json")
    again = Store(tmp_path / "data.json")
    assert again.data == store.data
    assert again.next_id() == 5


def test_missing_file_starts_empty(tmp_path):
    store = Store(tmp_path / "new" / "data.json")
    assert (store.data.tabs, store.data.items, store.data.sales, store.data.round) == ([], [], [], None)
    store.save()
    assert (tmp_path / "new" / "data.json").exists()


def test_interrupted_save_keeps_old_data(tmp_path, monkeypatch):
    store = filled(tmp_path / "data.json")
    store.data.items.clear()

    def fail(*_):
        raise OSError("power cut")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError):
        store.save()
    assert len(Store(tmp_path / "data.json").data.items) == 2


def test_damaged_file_uses_backup(tmp_path):
    path = tmp_path / "data.json"
    filled(path).save()  # the second save creates the backup
    path.write_text(path.read_text("utf-8")[:200], "utf-8")
    assert len(Store(path).data.items) == 2


def test_saving_after_damage_keeps_the_good_backup(tmp_path):
    path = tmp_path / "data.json"
    filled(path).save()
    path.write_text("{", "utf-8")
    store = Store(path)
    store.save()
    path.write_text("{", "utf-8")
    assert len(Store(path).data.items) == 2


def test_both_damaged_is_an_error(tmp_path):
    path = tmp_path / "data.json"
    filled(path).save()
    path.write_text("{", "utf-8")
    path.with_name("data.json.bak").write_text("[]", "utf-8")
    with pytest.raises(StoreError):
        Store(path)
    assert path.read_text("utf-8") == "{"


def test_archive_starts_fresh(tmp_path):
    store = filled(tmp_path / "data.json")
    old = store.archive(at(0))
    assert old.exists() and "2027-01-01" in old.name
    assert store.data.items == [] and Store(tmp_path / "data.json").data.items == []
    assert store.archive(at(0)) != old  # twice on one day keeps both


@pytest.mark.parametrize("damage", [
    lambda raw: raw["items"][0].update(state="lost"),
    lambda raw: raw["tabs"][0].update(name="My tab"),
    lambda raw: raw["sales"][0]["price"].update(amount="Infinity"),
    lambda raw: raw.update(version=99),
])  # fmt: skip
def test_unusable_content_falls_back_to_the_copy(tmp_path, damage):
    path = tmp_path / "data.json"
    filled(path).save()
    Store(path).save()
    raw = json.loads(path.read_text("utf-8"))
    damage(raw)
    path.write_text(json.dumps(raw), "utf-8")
    store = Store(path)
    assert store.data.items and store.damaged.exists()
    assert json.loads(store.damaged.read_text("utf-8")) == raw
    store.save()
    assert Store(path).damaged is None and json.loads(store.damaged.read_text("utf-8")) == raw


def test_endless_nesting_is_damage(tmp_path):
    path = tmp_path / "data.json"
    path.write_text("[" * 200_000, "utf-8")
    with pytest.raises(StoreError):
        Store(path)


def test_file_of_the_version_before_is_read(tmp_path):
    """Version 1 knew no payouts, no first listing and no time of the last check."""
    path = tmp_path / "data.json"
    filled(path)
    raw = json.loads(path.read_text("utf-8"))
    raw["version"] = 1
    del raw["sales_checked_at"], raw["sales"][0]["paid_at"]
    for entry in raw["items"]:
        del entry["listed_at"]
    path.write_text(json.dumps(raw), "utf-8")
    store = Store(path)
    assert store.damaged is None and store.data.sales_checked_at is None
    assert store.data.sales[0].paid_at is None
    assert [i.listed_at for i in store.data.items] == [at(1), None]
    store.save()
    assert json.loads(path.read_text("utf-8"))["version"] == 2


def test_new_times_are_kept(tmp_path):
    store = filled(tmp_path / "data.json")
    store.data.sales[0].paid_at = store.data.sales_checked_at = store.data.items[0].listed_at = at(7)
    store.save()
    assert Store(tmp_path / "data.json").data == store.data


def test_file_of_the_version_before_is_kept_once(tmp_path):
    """So that going back to the older app stays possible."""
    path, kept = tmp_path / "data.json", tmp_path / "data-version-1.json"
    filled(path)
    raw = json.loads(path.read_text("utf-8")) | {"version": 1}
    path.write_text(json.dumps(raw), "utf-8")
    (tmp_path / "data.json.bak").unlink(missing_ok=True)
    store = Store(path)
    for _ in range(3):
        store.save()
    assert json.loads(kept.read_text("utf-8")) == raw
    Store(path).save()
    assert len(list(tmp_path.glob("data-version-1*"))) == 1


def test_archive_keeps_changes_that_were_not_saved_yet(tmp_path):
    store = filled(tmp_path / "data.json")
    store.data.sales[0].reason = "changed just now"
    assert Store(store.archive(at(0))).data.sales[0].reason == "changed just now"


def test_data_folder_is_created(tmp_path):
    store = Store(tmp_path / "new" / "folder" / "data.json")
    store.save()
    assert store.path.is_file()
