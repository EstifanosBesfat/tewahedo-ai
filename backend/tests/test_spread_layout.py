"""Two book pages in one scan are read as two pages, never as long lines."""

from __future__ import annotations

from app.ingestion.layout import PageProfile, layout_page
from app.ingestion.ocr import OcrWord
from app.preparation.book_document import book_to_document, book_to_positions
from app.ingestion.book_extraction import page_record
from app.ingestion.ocr import OcrResult

WIDTH, HEIGHT = 2000, 1400
SPREAD = PageProfile(kind="spread", languages=("amh",))


def word(text: str, left: int, top: int, right: int, line: int, confidence: float = 90.0) -> OcrWord:
    # One Tesseract line id across both pages: exactly how a spread is misread.
    return OcrWord(text, confidence, left, top, right, top + 30, 1, 1, line)


def spread_words() -> list[OcrWord]:
    return [
        word("፶፪", 100, 60, 140, 1),
        word("፶፫", 1860, 60, 1900, 1),
        # Text close to the fold, high on the page, is body text and not a header.
        word("ግራአንድ", 100, 120, 500, 2),
        word("ከመሃልአጠገብ", 520, 120, 940, 2),
        word("ቀኝአንድ", 1060, 120, 1900, 2),
        word("ግራሁለት", 100, 180, 940, 3),
        word("ቀኝሁለት", 1060, 180, 1900, 3),
        word("www.ethiopianorthodox.org", 800, 1360, 1200, 4),
        word("–", 450, 1330, 470, 5),
        word("64", 480, 1330, 510, 5),
        word("–", 520, 1330, 540, 5),
    ]


def test_each_book_page_is_read_on_its_own() -> None:
    layout = layout_page(spread_words(), WIDTH, HEIGHT, SPREAD)
    assert [column.text for column in layout.columns] == [
        "ግራአንድ ከመሃልአጠገብ\nግራሁለት",
        "ቀኝአንድ\nቀኝሁለት",
    ]
    assert [column.language for column in layout.columns] == ["amh", "amh"]
    assert layout.flags == ()


def test_page_numbers_and_site_stamp_are_dropped_and_recorded() -> None:
    dropped = layout_page(spread_words(), WIDTH, HEIGHT, SPREAD).dropped_words
    assert {"፶፪", "፶፫", "64", "www.ethiopianorthodox.org"} <= set(dropped)


def test_a_spread_without_a_fold_is_flagged() -> None:
    words = [word("ረጅምመስመር", 100, 200 + 60 * i, 1900, i) for i in range(10)]
    layout = layout_page(words, WIDTH, HEIGHT, SPREAD)
    assert "gutter_not_found" in layout.flags


def test_a_whole_page_keeps_its_centred_title() -> None:
    words = [word("የጸሎትልምድ", 700, 80, 1300, 1), word("ጸሎትከመጀመራችን", 100, 400, 900, 2), word("13", 1850, 1330, 1880, 3)]
    layout = layout_page(words, WIDTH, HEIGHT, PageProfile(kind="page", languages=("amh",)))
    assert layout.text == "የጸሎትልምድ\nጸሎትከመጀመራችን"


def test_latin_debris_inside_an_amharic_line_is_dropped_but_not_a_latin_line() -> None:
    words = [
        word("ኦርቶዶክሳዊ", 100, 300, 400, 1), word("Ww", 410, 300, 450, 1), word("ተዋሕዶ", 460, 300, 700, 1),
        word("Daily", 100, 400, 200, 2), word("Readings", 210, 400, 400, 2),
    ]
    layout = layout_page(words, WIDTH, HEIGHT, PageProfile(kind="page", languages=("amh",)))
    assert layout.text == "ኦርቶዶክሳዊ ተዋሕዶ\nDaily Readings"


def records() -> list[dict]:
    result = OcrResult("", (), "amh", 300, 3, "test", WIDTH, HEIGHT, 90.0, tuple(spread_words()))
    layout = layout_page(result.words, WIDTH, HEIGHT, SPREAD)
    cover = layout_page(
        [word("ሽፋን", 100, 200, 400, 1)], WIDTH, HEIGHT, PageProfile("page", ("amh",), index=False)
    )
    return [
        page_record(1, result, cover, False, 0.0),
        page_record(2, result, layout, True, 0.0),
    ]


def test_book_document_reads_left_page_then_right_and_skips_the_cover() -> None:
    document = book_to_document("book", "book.pdf", 2, records())
    text = "".join("".join(chunk.text.split()) for chunk in document.chunks)
    assert text == "ግራአንድከመሃልአጠገብግራሁለትቀኝአንድቀኝሁለት"
    assert {(chunk.page_start, chunk.page_end) for chunk in document.chunks} == {(2, 2)}
    assert document.source_page_count == 2


def test_positions_follow_the_same_reading_order_as_the_text() -> None:
    positions = book_to_positions("book", "a" * 64, records())
    assert [page["pdf_page"] for page in positions["pages"]] == [2]
    page = positions["pages"][0]
    assert page["image_size"] == [WIDTH, HEIGHT]
    assert [[w[0] for w in line] for line in page["lines"]] == [
        ["ግራአንድ", "ከመሃልአጠገብ"], ["ግራሁለት"], ["ቀኝአንድ"], ["ቀኝሁለት"],
    ]
    assert page["lines"][0][0][1:] == [100, 120, 500, 150]
