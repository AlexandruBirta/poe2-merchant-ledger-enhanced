import json

import pytest

from ledger.layout import Rect
from ledger.settings import DEFAULT_KEYS, SIZES, Look, Settings, load, monitor_key

MAIN, LEFT, RIGHT = Rect(0, 0, 2560, 1440), Rect(-1440, 0, 1440, 2560), Rect(2560, 0, 2560, 1440)
SETUP = [(MAIN, 1.0), (LEFT, 1.0), (RIGHT, 1.0)]


def test_defaults():
    s = Settings()
    assert s.keys == {"check": "F7", "record_tab": "F8", "record_all": "F10", "prices": "F11", "overlay": "F3"}
    assert s.red == Look("both", "#E03131", 35, 3, False) and s.green == Look("both", "#40C057", 35, 3, True)
    assert (s.grid_lines, s.label_seconds, s.bar_scale, s.bar_position, s.prices_place) == (True, 15, 100, None, None)


def test_round_trip(tmp_path):
    s = Settings()
    s.red = Look("border", "#0000FF", 10, 5, True)
    s.keys["check"] = "Ctrl+F9"
    s.prices_place, s.bar_position = Rect(2600, 20, 700, 900), (5, 6)
    s.save(tmp_path / "settings.json")
    assert load(tmp_path / "settings.json") == s


def test_reset_look_keeps_keys():
    s = Settings()
    s.keys["check"], s.red, s.label_seconds = "F4", Look("fill", "#0000FF", 10, 5, True), 30
    s.reset_look()
    assert (s.red, s.label_seconds, s.keys["check"]) == (Settings().red, 15, "F4")


def test_reset_places_restores_the_size_too():
    s = Settings()
    s.bar_position, s.prices_place, s.bar_scale, s.bar_width = (1, 2), MAIN, 150, 300
    s.reset_places()
    assert (s.bar_position, s.prices_place, s.bar_scale, s.bar_width) == (None, None, 100, None)


@pytest.mark.parametrize("change", [
    SETUP[:2], [*SETUP, (Rect(5120, 0, 1920, 1080), 1.0)],
    [(MAIN, 1.0), (LEFT, 1.0), (Rect(2560, 200, 2560, 1440), 1.0)],
    [(MAIN, 1.0), (LEFT, 1.0), (Rect(2560, 0, 1920, 1080), 1.0)],
    [(MAIN, 1.25), (LEFT, 1.0), (RIGHT, 1.0)]])  # fmt: skip
def test_changed_monitors_reset_places(change):
    s = Settings()
    s.use_monitors(monitor_key(SETUP, MAIN))
    s.bar_position, s.prices_place, s.bar_scale, s.keys["check"] = (1, 2), RIGHT, 150, "F4"
    assert s.use_monitors(monitor_key(change, MAIN))
    assert (s.bar_position, s.prices_place, s.bar_scale, s.keys["check"]) == (None, None, 150, "F4")


def test_other_primary_monitor_resets_places():
    s = Settings()
    s.use_monitors(monitor_key(SETUP, MAIN))
    assert s.use_monitors(monitor_key(SETUP, RIGHT))


def test_same_monitors_keep_places():
    s = Settings()
    assert not s.use_monitors(monitor_key(SETUP, MAIN))  # the first time nothing can have changed
    s.prices_place = RIGHT
    assert not s.use_monitors(monitor_key(SETUP[::-1], MAIN)) and s.prices_place == RIGHT


def test_key_of_another_action_is_swapped():
    s = Settings()
    s.set_key("check", "f8")
    assert (s.keys["check"], s.keys["record_tab"]) == ("f8", "F7")
    assert len({k.upper() for k in s.keys.values()}) == len(DEFAULT_KEYS)


def test_same_key_again_changes_nothing():
    s = Settings()
    s.set_key("check", "F7")
    assert s.keys == DEFAULT_KEYS


def test_reset_keys():
    s = Settings()
    s.set_key("check", "F8")
    s.set_key("prices", "Ctrl+P")
    s.reset_keys()
    assert s.keys == DEFAULT_KEYS and s.keys is not DEFAULT_KEYS


@pytest.mark.parametrize("raw,size", [(125, 125), (101, 100), (0, 100), (1000, 100), ("125", 100), (None, 100)])
def test_sizes_are_read_or_get_their_default(tmp_path, raw, size):
    assert 100 in SIZES and min(SIZES) < 100 < max(SIZES)
    (tmp_path / "settings.json").write_text(json.dumps({"window_size": raw, "prices_size": raw}), "utf-8")
    s = load(tmp_path / "settings.json")
    assert (s.window_size, s.prices_size) == (size, size)


def test_price_list_has_no_room_for_the_largest_size(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"window_size": 150, "prices_size": 150}), "utf-8")
    s = load(tmp_path / "settings.json")
    assert (s.window_size, s.prices_size) == (150, 100)


def test_bad_key_is_refused():
    s = Settings()
    with pytest.raises(ValueError):
        s.set_key("check", "K")
    s.set_key("check", "F4")
    assert s.keys["check"] == "F4"


@pytest.mark.parametrize("text", ["", "{", "[]", '{"keys": 5}'])
def test_damaged_file_gives_defaults(tmp_path, text):
    (tmp_path / "settings.json").write_text(text, "utf-8")
    assert load(tmp_path / "settings.json") == Settings()


@pytest.mark.parametrize("field,value", [
    ("red", {"style": "dots", "colour": "#E03131", "opacity": 35, "width": 3, "tick": False}),
    ("red", {"style": "both", "colour": "red", "opacity": 35, "width": 3, "tick": False}),
    ("red", {"style": "both", "colour": "#E03131", "opacity": 300, "width": 3, "tick": False}),
    ("label_seconds", 500), ("bar_scale", "big"), ("bar_position", [1]), ("prices_place", {"x": 1}),
    ("keys", {"check": "F8", "record_tab": "F8"})])  # fmt: skip
def test_bad_values_fall_back_to_defaults(tmp_path, field, value):
    path = tmp_path / "settings.json"
    Settings(grid_lines=False).save(path)
    path.write_text(json.dumps(json.loads(path.read_text("utf-8")) | {field: value}), "utf-8")
    loaded = load(path)
    assert getattr(loaded, field) == getattr(Settings(), field) and loaded.grid_lines is False


@pytest.mark.parametrize("text", ['{"bar_width": Infinity}', '{"bar_position": [Infinity, 1]}', "[" * 200_000])
def test_extreme_file_gives_defaults(tmp_path, text):
    path = tmp_path / "settings.json"
    path.write_text(text, "utf-8")
    assert load(path) == Settings()


def test_new_settings_have_limits(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"people": 0, "remind_hours": 500}', "utf-8")
    assert (load(path).people, load(path).remind_hours) == (1, 8)


@pytest.mark.parametrize("name,low,high", [
    ("label_seconds", 5, 60), ("bar_scale", 70, 200), ("bar_width", 100, 10_000), ("remind_hours", 0, 72),
    ("people", 1, 99)])  # fmt: skip
def test_limits_of_numbers(tmp_path, name, low, high):
    path = tmp_path / "settings.json"
    for value, used in ((low, True), (high, True), (low - 1, False), (high + 1, False), (True, False)):
        path.write_text(json.dumps({name: value}), "utf-8")
        assert getattr(load(path), name) == (value if used else getattr(Settings(), name)), value


@pytest.mark.parametrize("keys", [{"check": "Banana"}, {"check": "K"}, {"check": "Ctrl+C"}, {"check": "f8"}])
def test_keys_that_cannot_work_are_not_taken_from_the_file(tmp_path, keys):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"keys": DEFAULT_KEYS | keys}), "utf-8")
    assert load(path).keys == DEFAULT_KEYS
    path.write_text(json.dumps({"keys": DEFAULT_KEYS | {"check": "F4"}}), "utf-8")
    assert load(path).keys["check"] == "F4"


def test_settings_create_their_folder(tmp_path):
    Settings(people=3).save(tmp_path / "new" / "folder" / "settings.json")
    assert load(tmp_path / "new" / "folder" / "settings.json").people == 3


@pytest.mark.parametrize("opacity,width,used", [(0, 1, True), (100, 8, True), (-1, 3, False), (101, 3, False),
                                                (35, 0, False), (35, 9, False)])  # fmt: skip
def test_limits_of_the_look(tmp_path, opacity, width, used):
    look = {"style": "both", "colour": "#123456", "opacity": opacity, "width": width, "tick": True}
    (tmp_path / "settings.json").write_text(json.dumps({"red": look}), "utf-8")
    assert (load(tmp_path / "settings.json").red.colour == "#123456") == used
