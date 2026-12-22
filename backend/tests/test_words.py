"""Word matching finds a passage by its words, not only by its meaning."""

from __future__ import annotations

from app.retrieval.words import WordIndex

UNITS = [
    ("book:chunk-0001", "ንስሐ ወደ እግዚአብሔር መመለስ ነው"),
    ("book:chunk-0002", "በኃጢአቱ ላይ በመናዘዝና በንስሐ ታጥቦ"),
    ("book:chunk-0003", "ስለ ጾም የተሰጠ ትምህርት"),
]


def test_an_inflected_word_still_matches() -> None:
    assert WordIndex(UNITS).parents("መናዘዝ ለምን አስፈለገ?", 1) == ["book:chunk-0002"]


def test_spelling_variants_match() -> None:
    assert WordIndex(UNITS).parents("ኀጢአት", 1) == ["book:chunk-0002"]


def test_nothing_shared_finds_nothing() -> None:
    assert WordIndex(UNITS).parents("xyz", 3) == []
    assert WordIndex([]).parents("ንስሐ", 3) == []
