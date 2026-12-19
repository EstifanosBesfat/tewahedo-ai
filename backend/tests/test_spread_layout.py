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


def small_chunk(index: int, text: str, page: int):
    from app.preparation.schemas import PreparedChunk

    return PreparedChunk(
        chunk_id=f"b:chunk-{index:04d}", document_id="b", page_start=page, page_end=page,
        text=text, extraction_method="ocr" if page < 9 else "pymupdf", source_quality_score=90 - index,
    )


def test_short_list_items_stay_together_as_one_passage() -> None:
    from app.preparation.book_document import merge_short_chunks

    items = [small_chunk(i, f"{i}. ጸሎት " + "ሀ" * 50, page=i) for i in range(1, 8)]
    merged = merge_short_chunks(items, minimum=400, maximum=1200)
    assert len(merged) == 1
    assert merged[0].text == "\n\n".join(item.text for item in items)
    assert (merged[0].page_start, merged[0].page_end) == (1, 7)
    assert merged[0].source_quality_score == 83


def test_full_passages_are_not_merged_past_the_limit() -> None:
    from app.preparation.book_document import merge_short_chunks

    chunks = [small_chunk(1, "ሀ" * 1000, 1), small_chunk(2, "ለ" * 300, 2), small_chunk(3, "መ" * 1000, 3)]
    merged = merge_short_chunks(chunks, minimum=400, maximum=1200)
    assert [len(chunk.text) for chunk in merged] == [1000, 300, 1000]


def ocr_result(words: list[OcrWord]) -> OcrResult:
    return OcrResult("", (), "amh", 300, 3, "test", WIDTH, HEIGHT, 90.0, tuple(words))


def test_a_spread_is_ocred_one_book_page_at_a_time() -> None:
    from app.ingestion.page_reader import ocr_spread

    merged = [word("ግራ", 100, 200, 940, 1), word("ቀኝ", 1060, 200, 1900, 1)]
    calls: list[tuple[float, float] | None] = []

    def ocr(_page, x_range=None) -> OcrResult:
        calls.append(x_range)
        if x_range is None:
            return ocr_result(merged)
        return ocr_result([merged[0] if x_range[0] == 0 else merged[1]])

    result = ocr_spread(None, ocr)
    assert len(calls) == 3
    fold = calls[1][1]
    assert calls[1] == (0.0, fold) and calls[2] == (fold, 1.0)
    assert 0.47 < fold < 0.53
    # The same Tesseract ids on both pages must not join into one line.
    layout = layout_page(result.words, WIDTH, HEIGHT, SPREAD)
    assert [column.text for column in layout.columns] == ["ግራ", "ቀኝ"]


def test_the_fold_is_estimated_when_ocr_ran_across_it() -> None:
    from app.ingestion.layout import estimate_fold

    words = [word("ግራ", 100, 200 + 50 * i, 930, i) for i in range(20)]
    words += [word("ቀኝ", 1070, 200 + 50 * i, 1900, i) for i in range(20)]
    words += [word("ቆሻሻ", 900, 200 + 50 * i, 1100, i) for i in range(6)]
    assert 930 < estimate_fold(words, WIDTH) < 1070


def test_an_empty_scan_stays_empty() -> None:
    from app.ingestion.page_reader import ocr_spread

    assert ocr_spread(None, lambda _page, x_range=None: ocr_result([])).words == ()


def test_rule_line_noise_and_misread_page_numbers_are_dropped() -> None:
    words = [
        word("ዴዴጽጻጸጸ", 100, 60, 900, 1, confidence=31),
        word("፻፲ፀ", 1800, 60, 1860, 2, confidence=59),
        word("የመለሰውንየወኅኒ", 100, 300, 900, 3),
        word("ጠባቂስንመለከት", 100, 360, 900, 4, confidence=42),
        word("ነው።", 100, 1300, 180, 5),
    ]
    layout = layout_page(words, WIDTH, HEIGHT, PageProfile(kind="page", languages=("amh",)))
    # A long doubtful line in the body stays: losing Church text is worse than a typo.
    assert layout.text == "የመለሰውንየወኅኒ\nጠባቂስንመለከት\nነው።"


def test_marks_along_the_fold_neither_block_the_split_nor_stay_in_the_text() -> None:
    words = []
    for i in range(20):
        top = 250 + 40 * i
        words.append(word(f"ግራገጽ{i}", 100, top, 930, i))
        words.append(word("|" if i % 2 else "1.", 985, top, 1020, i))
        words.append(word(f"ቀኝገጽ{i}", 1070, top, 1900, i))
    layout = layout_page(words, WIDTH, HEIGHT, SPREAD)
    assert layout.flags == ()
    assert layout.columns[0].text == "\n".join(f"ግራገጽ{i}" for i in range(20))
    assert layout.columns[1].text == "\n".join(f"ቀኝገጽ{i}" for i in range(20))


def test_a_verse_number_next_to_the_fold_is_kept() -> None:
    words = [word("ሮሜ", 100, 300, 800, 1), word("፲፪፥፭።", 820, 300, 960, 1), word("ቀኝገጽ", 1070, 300, 1900, 1)]
    assert layout_page(words, WIDTH, HEIGHT, SPREAD).columns[0].text == "ሮሜ ፲፪፥፭።"
