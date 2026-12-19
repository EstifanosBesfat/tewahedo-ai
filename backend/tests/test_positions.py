"""Quotes are located on the page from recorded word boxes."""

import json
from pathlib import Path

import pytest

from app.sources.positions import PositionStore


@pytest.fixture()
def store(tmp_path: Path) -> PositionStore:
    pages = [
        {
            "pdf_page": 1,
            "image_size": [100, 200],
            "lines": [
                [["ርዕስ", 10, 10, 30, 20]],
                [["ሜሮን", 10, 40, 30, 50], ["ማለት", 40, 38, 60, 50], ["ቅዱስ", 70, 40, 90, 52]],
                [["ቅብዕ", 10, 60, 30, 70], ["ነዉ።", 40, 60, 60, 70]],
            ],
        },
        {
            "pdf_page": 2,
            "image_size": [100, 200],
            "lines": [[["ተጠማቂዉ", 10, 20, 50, 30], ["ይቀባል።", 60, 20, 90, 30]]],
        },
    ]
    body = {"document_id": "meron", "sha256": "abc", "pages": pages}
    (tmp_path / "meron.json").write_text(json.dumps(body), encoding="utf-8")
    return PositionStore(tmp_path)


def test_one_box_per_line_as_page_fractions(store: PositionStore) -> None:
    assert store.locate("meron", "abc", (1, 2), "ማለት ቅዱስ ቅብዕ ነዉ") == {
        1: [(0.4, 0.19, 0.9, 0.26), (0.1, 0.3, 0.6, 0.35)]
    }


def test_a_quote_across_a_page_break_marks_both_pages(store: PositionStore) -> None:
    located = store.locate("meron", "abc", (1, 2), "ቅብዕ ነዉ። ተጠማቂዉ ይቀባል።")
    assert list(located) == [1, 2]


def test_nothing_is_guessed(store: PositionStore) -> None:
    assert store.locate("meron", "abc", (1, 2), "ይህ ጽሑፍ በመጽሐፉ ውስጥ የለም") == {}
    assert store.locate("meron", "other", (1, 2), "ማለት ቅዱስ ቅብዕ ነዉ") == {}
    assert store.locate("unknown", "abc", (1, 2), "ማለት ቅዱስ ቅብዕ ነዉ") == {}
