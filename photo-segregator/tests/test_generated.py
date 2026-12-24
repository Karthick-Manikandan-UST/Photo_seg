"""Tests for generated functions using fake data."""
"""Tests the approved generated function on fake data. No real photos are read."""
import pytest

from src.codegen import latest_generated, load_generated


class FakeDB:
    def __init__(self, rows):
        self.rows = rows

    def photos_for_people(self, names):
        wanted = set(names)
        return [dict(r, people=list(r["people"])) for r in self.rows if wanted & set(r["people"])]

    def all_names(self):
        return sorted({n for r in self.rows for n in r["people"]})


ROWS = [
    {"photo_id": "Madurai/a1.jpg", "taken_at": "2024-03-01", "people": ["Alice"]},
    {"photo_id": "Madurai/theppakulam/t1.jpg", "taken_at": "2025-07-10", "people": ["Alice", "Bob"]},
    {"photo_id": "Madurai/theppakulam/t2.jpg", "taken_at": "2025-07-11", "people": ["Bob"]},
    {"photo_id": "x/c.jpg", "taken_at": "2025-01-01", "people": ["Carol"]},
]
DATES = {r["photo_id"]: r["taken_at"] for r in ROWS}


@pytest.fixture
def fn():
    path = latest_generated()
    if path is None:
        pytest.skip("no approved generated function yet")
    return load_generated(path)


def run(fn, names, group_by, dedupe="duplicate", start=None, end=None):
    return fn(FakeDB(ROWS), names, group_by, start, end, dedupe)


def test_only_requested_people_are_returned(fn):
    out = run(fn, ["Alice"], "year")
    assert {r["photo_id"] for r in out} == {"Madurai/a1.jpg", "Madurai/theppakulam/t1.jpg"}


def test_year_folders(fn):
    folders = {r["photo_id"]: r["folder"] for r in run(fn, ["Alice"], "year")}
    assert folders["Madurai/a1.jpg"] == "2024"
    assert folders["Madurai/theppakulam/t1.jpg"] == "2025"


def test_person_duplicate_places_group_photo_under_each_person(fn):
    out = run(fn, ["Alice", "Bob"], "person", "duplicate")
    t1_folders = {r["folder"] for r in out if r["photo_id"] == "Madurai/theppakulam/t1.jpg"}
    assert t1_folders == {"Alice", "Bob"}


def test_group_folder_names_all_people_in_the_photo(fn):
    out = run(fn, ["Alice", "Bob"], "group")
    t1 = [r["folder"] for r in out if r["photo_id"] == "Madurai/theppakulam/t1.jpg"]
    assert len(t1) == 1 and "Alice" in t1[0] and "Bob" in t1[0]


def test_primary_gives_each_photo_once(fn):
    out = run(fn, ["Alice", "Bob"], "person", "primary")
    ids = [r["photo_id"] for r in out]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("group_by", ["person", "group", "year", "year_month", "person_year"])
def test_folder_values_are_safe(fn, group_by):
    for r in run(fn, ["Alice", "Bob"], group_by):
        assert isinstance(r["photo_id"], str)
        assert isinstance(r["folder"], str)
        assert not r["folder"].startswith("/")
        assert ".." not in r["folder"]
        assert "\\" not in r["folder"]


def test_date_range_is_inclusive(fn):
    out = run(fn, ["Alice", "Bob"], "year", start="2025-01-01", end="2025-07-10")
    for r in out:
        assert "2025-01-01" <= DATES[r["photo_id"]] <= "2025-07-10"


def test_no_names_returns_empty(fn):
    assert run(fn, [], "year") == []