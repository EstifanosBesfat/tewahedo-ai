"""Column-aware page layout from OCR word boxes. No Tesseract needed."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.ingestion.layout import (
    BookLayout,
    PageProfile,
    ethiopic_number,
    find_gutter,
    layout_page,
)
from app.ingestion.ocr import OcrWord

WIDTH = 2000
HEIGHT = 3000


def word(text, left, top, right, block, line, confidence=90.0, paragraph=1) -> OcrWord:
    return OcrWord(
        text=text,
        confidence=confidence,
        left=left,
        top=top,
        right=right,
        bottom=top + 40,
        block=block,
        paragraph=paragraph,
        line=line,
    )


def two_column_page() -> list[OcrWord]:
    """Running header, page number, then left/right lines at the same heights.

    Tesseract merged the second body row across both columns (same block and
    line ids), which is exactly what must not leak into the text.
    """
    return [
        word("ሃይማኖተ", 880, 200, 990, block=1, line=1),
        word("አበው", 1010, 200, 1120, block=1, line=1),
        word("፳፯", 1800, 205, 1860, block=2, line=1),
        word("|..ጳ።።ስከክ", 940, 260, 1060, block=3, line=1, confidence=4.0),
        word("ግዕዝ-አንድ", 100, 500, 400, block=4, line=1),
        word("ግዕዝ-ሁለት", 450, 500, 900, block=4, line=1),
        word("አማርኛ-አንድ", 1100, 505, 1500, block=5, line=1),
        word("አማርኛ-ሁለት", 1550, 505, 1900, block=5, line=1),
        word("ግዕዝ-ሦስት", 100, 600, 900, block=6, line=1),
        word("አማርኛ-ሦስት", 1100, 602, 1900, block=6, line=1),
        word("ግዕዝ-አራት", 100, 700, 900, block=4, line=2),
        word("አማርኛ-አራት", 1100, 700, 1900, block=5, line=2),
    ]


def test_ethiopic_numbers() -> None:
    assert ethiopic_number("፳፯") == 27
    assert ethiopic_number("፲") == 10
    assert ethiopic_number("፻") == 100
    assert ethiopic_number("፻፳") == 120
    assert ethiopic_number("፪፻፴፬") == 234
    assert ethiopic_number("፭፻፺፰") == 598


@pytest.mark.parametrize("label", ["", "፻2", "27", "፳a", "፳፳"])
def test_ethiopic_number_rejects_misreads(label: str) -> None:
    assert ethiopic_number(label) is None


def test_finds_the_gutter_between_columns() -> None:
    gutter = find_gutter(two_column_page(), WIDTH)
    assert gutter is not None
    assert 900 < gutter < 1100


def test_single_column_page_has_no_gutter() -> None:
    words = [word(f"ቃል{i}", 100, 500 + 60 * i, 1900, block=1, line=i) for i in range(10)]
    assert find_gutter(words, WIDTH) is None


def test_parallel_page_never_mixes_columns() -> None:
    layout = layout_page(
        two_column_page(), WIDTH, HEIGHT, PageProfile(kind="parallel", languages=("gez", "amh"))
    )
    left, right = layout.columns
    assert left.language == "gez"
    assert right.language == "amh"
    assert left.text == "ግዕዝ-አንድ ግዕዝ-ሁለት\nግዕዝ-ሦስት\nግዕዝ-አራት"
    assert right.text == "አማርኛ-አንድ አማርኛ-ሁለት\nአማርኛ-ሦስት\nአማርኛ-አራት"
    assert layout.flags == ()


def test_header_page_number_and_noise_stay_out_of_the_body() -> None:
    layout = layout_page(
        two_column_page(), WIDTH, HEIGHT, PageProfile(kind="parallel", languages=("gez", "amh"))
    )
    body = "\n".join(column.text for column in layout.columns)
    assert "ሃይማኖተ" not in body
    assert "፳፯" not in body
    assert "ጳ" not in body
    assert layout.header_text == "ሃይማኖተ አበው"
    assert layout.printed_page_label == "፳፯"
    assert layout.printed_page_number == 27
    assert "|..ጳ።።ስከክ" in layout.dropped_words


def test_unreadable_page_number_is_not_invented() -> None:
    words = [w for w in two_column_page() if w.text != "፳፯"]
    words.append(word("፻2", 1800, 205, 1860, block=2, line=1))
    layout = layout_page(words, WIDTH, HEIGHT, PageProfile(kind="parallel", languages=("gez", "amh")))
    assert layout.printed_page_label is None
    assert layout.printed_page_number is None
    assert "unreadable_page_number" in layout.flags


def test_two_column_continuous_text_reads_left_then_right() -> None:
    layout = layout_page(
        two_column_page(), WIDTH, HEIGHT, PageProfile(kind="two_column", languages=("amh",))
    )
    assert [column.language for column in layout.columns] == ["amh", "amh"]
    assert layout.text.index("ግዕዝ-አራት") < layout.text.index("አማርኛ-አንድ")


def test_missing_gutter_on_a_column_page_is_flagged() -> None:
    words = [word(f"ቃል{i}", 100, 500 + 60 * i, 1900, block=1, line=i) for i in range(10)]
    layout = layout_page(words, WIDTH, HEIGHT, PageProfile(kind="parallel", languages=("gez", "amh")))
    assert "gutter_not_found" in layout.flags
    assert len(layout.columns) == 1


def test_lines_keep_their_boxes() -> None:
    layout = layout_page(
        two_column_page(), WIDTH, HEIGHT, PageProfile(kind="parallel", languages=("gez", "amh"))
    )
    first = layout.columns[0].lines[0]
    assert (first.left, first.top, first.right, first.bottom) == (100, 500, 900, 540)


def test_book_layout_picks_the_profile_for_each_page(tmp_path: Path) -> None:
    config = {
        "document_id": "haymanote-abew",
        "title": "ሃይማኖተ አበው",
        "page_ranges": [
            {"first": 1, "last": 3, "kind": "single", "languages": ["amh"], "index": False},
            {"first": 4, "last": 13, "kind": "two_column", "languages": ["amh"]},
            {"first": 14, "last": 598, "kind": "parallel", "languages": ["gez", "amh"]},
        ],
    }
    path = tmp_path / "layout.json"
    path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    book = BookLayout.load(path)
    assert book.profile_for(2) == PageProfile(kind="single", languages=("amh",), index=False)
    assert book.profile_for(21).kind == "parallel"
    with pytest.raises(ValueError):
        book.profile_for(599)


def test_book_layout_rejects_overlapping_ranges(tmp_path: Path) -> None:
    path = tmp_path / "layout.json"
    path.write_text(
        json.dumps(
            {
                "document_id": "x",
                "title": "x",
                "page_ranges": [
                    {"first": 1, "last": 5, "kind": "single", "languages": ["amh"]},
                    {"first": 5, "last": 9, "kind": "single", "languages": ["amh"]},
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        BookLayout.load(path)


def test_chapter_number_in_a_column_header_is_not_a_page_number() -> None:
    words = [w for w in two_column_page() if w.text != "፳፯"]
    # «ዘዮሐንስ ፡ ም ፡ ፻፪» sits in the right column's header, not at the page edge.
    words.append(word("ዘዮሐንስ", 1300, 300, 1500, block=7, line=1))
    words.append(word("፻፪", 1520, 300, 1580, block=7, line=1))
    layout = layout_page(words, WIDTH, HEIGHT, PageProfile(kind="parallel", languages=("gez", "amh")))
    assert layout.printed_page_number is None
    assert "unreadable_page_number" not in layout.flags
    assert "ዘዮሐንስ ፻፪" in layout.columns[1].text


def test_page_number_at_the_left_edge_on_even_pages() -> None:
    words = [w for w in two_column_page() if w.text != "፳፯"]
    words.append(word("፳፰", 120, 205, 180, block=2, line=1))
    layout = layout_page(words, WIDTH, HEIGHT, PageProfile(kind="parallel", languages=("gez", "amh")))
    assert layout.printed_page_number == 28
