"""Pair Ge'ez paragraphs with their Amharic translation by row position."""

from __future__ import annotations

from app.ingestion.parallel import pair_book


def line(text: str, left: int, top: int, confidence: float = 85.0, width: int = 700) -> dict:
    return {"text": text, "confidence": confidence, "box": [left, top, left + width, top + 40]}


def page(number: int, gez: list[dict], amh: list[dict], kind: str = "parallel", index: bool = True) -> dict:
    return {
        "pdf_page": number,
        "kind": kind,
        "index": index,
        "flags": [],
        "columns": [
            {"index": 0, "language": "gez", "lines": gez},
            {"index": 1, "language": "amh", "lines": amh},
        ],
    }


def two_paragraph_page(number: int) -> dict:
    gez = [
        line("እልመስጦአግያ ፡ ም ፡ ፪", 595, 450, width=300),
        line("ምዕራፍ ፡ ፪ ።", 690, 600, width=150),
        line("፩ ፤ ይቤሉ ሐዋርያት", 360, 690),
        line("ወጳውሎስ ንዋይ ኅሩይ", 432, 750),
        line("፪ ፤ ወይእቲ ሃይማኖት", 362, 1150),
        line("እንተ መሐሮሙ", 433, 1210),
        line("1=;", 250, 1160, confidence=30, width=40),
    ]
    amh = [
        line("እልመስጦአግያ ፡ ም ፡ ፪", 1556, 444, width=300),
        line("ምዕራፍ ፡ ፪።", 1647, 576, width=150),
        line("ዐሥራ ሁለቱ ሐዋርያት", 1416, 677),
        line("የጌታ ወንድም", 1416, 744),
        line("ይህቺውም ሃይማኖት", 1418, 1137),
        line("ያስተማራቸው ናት", 1418, 1200),
    ]
    return page(number, gez, amh)


def test_paragraphs_pair_by_row_position() -> None:
    passages = pair_book("book", [two_paragraph_page(15)])
    assert [p["gez_text"] for p in passages] == [
        "፩ ፤ ይቤሉ ሐዋርያት\nወጳውሎስ ንዋይ ኅሩይ",
        "፪ ፤ ወይእቲ ሃይማኖት\nእንተ መሐሮሙ",
    ]
    assert [p["amh_text"] for p in passages] == [
        "ዐሥራ ሁለቱ ሐዋርያት\nየጌታ ወንድም",
        "ይህቺውም ሃይማኖት\nያስተማራቸው ናት",
    ]
    assert all(p["aligned"] for p in passages)
    assert passages[0]["passage_id"] == "book:p0015-01"
    assert passages[0]["pdf_pages"] == [15, 15]


def test_headings_and_column_header_become_context() -> None:
    first = pair_book("book", [two_paragraph_page(15)])[0]
    assert first["section"] == "ምዕራፍ ፡ ፪ ።"
    assert first["column_header"] == "እልመስጦአግያ ፡ ም ፡ ፪"
    assert "ምዕራፍ" not in first["gez_text"]
    assert "እልመስጦአግያ" not in first["amh_text"]


def test_margin_noise_is_dropped_but_counted() -> None:
    passages = pair_book("book", [two_paragraph_page(15)])
    assert "1=;" not in passages[1]["gez_text"]
    assert passages[1]["dropped_lines"] == ["1=;"]


def test_boxes_are_kept_per_column_and_page() -> None:
    first = pair_book("book", [two_paragraph_page(15)])[0]
    assert first["gez_boxes"][0] == {"pdf_page": 15, "box": [360, 690, 1060, 730]}
    assert first["amh_boxes"][-1] == {"pdf_page": 15, "box": [1416, 744, 2116, 784]}


def test_text_before_the_first_start_continues_the_previous_page() -> None:
    next_page = page(
        16,
        [line("ዘይመጽእ ።", 432, 500), line("፫ ፤ ዘቅድመ ሀሎ", 360, 900)],
        [line("የሚመጣው ነው ።", 1416, 495), line("ቅድመ ዓለም የነበረው", 1416, 895)],
    )
    passages = pair_book("book", [two_paragraph_page(15), next_page])
    assert len(passages) == 3
    assert passages[1]["gez_text"].endswith("እንተ መሐሮሙ\nዘይመጽእ ።")
    assert passages[1]["amh_text"].endswith("ያስተማራቸው ናት\nየሚመጣው ነው ።")
    assert passages[1]["pdf_pages"] == [15, 16]
    assert passages[2]["passage_id"] == "book:p0016-01"


def test_a_start_without_a_matching_amharic_row_is_flagged() -> None:
    lonely = page(
        20,
        [
            line("፩ ፤ ቃል", 360, 700),
            line("ቃል ካልእ", 432, 760),
            line("ቃል ሣልስ", 432, 820),
            line("፪ ፤ ቃል ራብዕ", 360, 1500),
        ],
        [line("ቃል", 1416, 695), line("ሌላ ቃል", 1416, 760), line("ሦስተኛ", 1416, 1300)],
    )
    passages = pair_book("book", [lonely])
    assert passages[0]["aligned"] is True
    assert passages[1]["aligned"] is False


def test_non_parallel_and_unindexed_pages_are_skipped() -> None:
    front = page(3, [line("መቅድም", 360, 700)], [line("መቅድም", 1416, 700)], kind="two_column")
    table = page(10, [line("ማውጫ", 360, 700)], [line("ማውጫ", 1416, 700)], index=False)
    assert pair_book("book", [front, table]) == []


def test_tilted_column_uses_a_local_margin() -> None:
    # The scan is tilted: the body margin drifts from 380 to 470 down the page,
    # and a start near the bottom (x=410) is right of the top body margin.
    gez = [
        line("፩ ፤ ቃል", 300, 500),
        line("ቃል", 380, 560),
        line("ቃል", 382, 620),
        line("ቃል", 384, 680),
        line("፪ ፤ ቃል", 410, 2500),
        line("ቃል", 468, 2560),
        line("ቃል", 470, 2620),
        line("ቃል", 472, 2680),
    ]
    amh = [line("ቃል", 1416, 500), line("ቃል", 1416, 2500)]
    passages = pair_book("book", [page(30, gez, amh)])
    assert len(passages) == 2
    assert all(p["aligned"] for p in passages)


def test_outdented_line_without_a_paragraph_number_is_not_a_start() -> None:
    gez = [
        line("፩ ፤ ቃል", 300, 500),
        line("ቃል", 380, 560),
        line(".. አሙታን ፡ አመ ሣልስት ፤ ዕለት።", 300, 620),
        line("ቃል", 380, 680),
        line("ቃል", 380, 740),
    ]
    amh = [line("ቃል", 1416, 500)]
    assert len(pair_book("book", [page(31, gez, amh)])) == 1


def test_junk_before_a_paragraph_number_still_starts_a_paragraph() -> None:
    gez = [
        line("፩ ፤ ቃል", 300, 500),
        line("ቃል", 380, 560),
        line("ቃል", 380, 620),
        line("- ፲፰፥ ወተሐፅነ", 300, 700),
        line("ቃል", 380, 760),
    ]
    amh = [line("ቃል", 1416, 500), line("ቃል", 1416, 700)]
    passages = pair_book("book", [page(32, gez, amh)])
    assert len(passages) == 2
    assert passages[1]["number_ocr"] == "፲፰"


def test_a_lone_bar_is_noise() -> None:
    gez = [line("፩ ፤ ቃል", 300, 500), line("ቃል", 380, 560), line("ቃል", 380, 620), line("|", 300, 600, confidence=95)]
    amh = [line("ቃል", 1416, 500)]
    passages = pair_book("book", [page(33, gez, amh)])
    assert len(passages) == 1
    assert passages[0]["dropped_lines"] == ["|"]


def test_start_number_forms_seen_in_the_scan() -> None:
    from app.ingestion.parallel import _start_number

    assert _start_number("፲፪፤ አቅረበነ ኀቤሁ") == "፲፪"
    assert _start_number("8 ፤ ይቤሉ") == "8"
    assert _start_number("ፄ፤ ዘለብሶ") == "ፄ"
    assert _start_number("፲5 1 እስመ፤ዘዝበጽድቅ") == "፲5"
    assert _start_number("- ፲፰፥ ወተሐፅነ") == "፲፰"
    # The number was lost to the margin; the line opens with the separator.
    assert _start_number("፣፤ መስፍነ ፤ መንግሥት") == ""
    assert _start_number("ወጳውሎስ ንዋይ ኅሩይ") is None
    assert _start_number(".. አሙታን ፡ አመ ሣልስት") is None


def test_passages_carry_the_mean_ocr_confidence_of_their_amharic_lines() -> None:
    gez = [line("፩ ፤ ቃል", 300, 500), line("ቃል", 380, 560), line("ቃል", 380, 620)]
    amh = [line("ቃል", 1416, 500, confidence=80), line("ቃል", 1416, 560, confidence=60)]
    passage = pair_book("book", [page(40, gez, amh)])[0]
    assert passage["amh_confidence"] == 70.0
