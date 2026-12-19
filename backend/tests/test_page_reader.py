"""Use a PDF's own text only when it is the page's real text."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from app.ingestion.extractor import extract_pdf
from app.ingestion.ocr import OcrResult, OcrWord
from app.ingestion.page_reader import has_real_text, read_page

FONT = Path("C:/Windows/Fonts/nyala.ttf")
EBRIMA = Path("C:/Windows/Fonts/ebrima.ttf")


def scanned_page(document: pymupdf.Document, text: str = "", image_share: float = 1.0) -> pymupdf.Page:
    page = document.new_page(width=400, height=600)
    pixmap = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 40, 60))
    pixmap.clear_with(255)
    page.insert_image(pymupdf.Rect(0, 0, 400, 600 * image_share), pixmap=pixmap)
    if text:
        page.insert_text((50, 580), text)
    return page


def fake_ocr(page: pymupdf.Page) -> OcrResult:
    word = OcrWord("ከምስሉ", 90.0, 10, 10, 60, 30, 1, 1, 1)
    return OcrResult("ከምስሉ\n", (), "amh", 300, 3, "test", 1667, 2500, 90.0, (word,))


@pytest.mark.parametrize("stamp", ["CamScanner", "www.ethiopianorthodox.org"])
def test_a_scanner_stamp_is_not_the_text_of_a_scanned_page(stamp: str) -> None:
    page = scanned_page(pymupdf.open(), stamp)
    assert not has_real_text(page, page.get_text("text"))
    result, method = read_page(page, ocr=fake_ocr)
    assert method == "ocr"
    assert result.words[0].text == "ከምስሉ"


def test_a_short_text_page_without_a_scan_keeps_its_text() -> None:
    page = pymupdf.open().new_page()
    page.insert_text((50, 50), "www.ethiopianorthodox.org")
    assert has_real_text(page, page.get_text("text"))


def test_a_small_logo_does_not_make_a_page_a_scan() -> None:
    page = scanned_page(pymupdf.open(), "Contact the publisher here", image_share=0.1)
    assert has_real_text(page, page.get_text("text"))


def test_extractor_ocrs_a_stamped_scan(tmp_path: Path) -> None:
    document = pymupdf.open()
    scanned_page(document, "CamScanner")
    path = tmp_path / "stamped.pdf"
    document.save(path)
    extracted = extract_pdf(path, "stamped.pdf", ocr_engine=lambda page: "የመጽሐፉ እውነተኛ ጽሑፍ ነው።")
    assert extracted.pages[0].extraction_method == "ocr"
    assert extracted.pages[0].text == "የመጽሐፉ እውነተኛ ጽሑፍ ነው።"


def test_amharic_text_over_a_background_picture_is_read_without_ocr() -> None:
    font = next((path for path in (FONT, EBRIMA) if path.is_file()), None)
    if font is None:
        pytest.skip("no Ethiopic font on this machine")
    page = scanned_page(pymupdf.open())
    page.insert_text((40, 100), "ጸሎት ሰውና እግዚአብሔር የሚገናኙበት መንገድ ነው", fontname="eth", fontfile=str(font))

    def no_ocr(_page: pymupdf.Page) -> OcrResult:
        raise AssertionError("digital text must not be OCRed")

    result, method = read_page(page, ocr=no_ocr)
    assert method == "pymupdf"
    assert [word.text for word in result.words][:2] == ["ጸሎት", "ሰውና"]
    first = result.words[0]
    # Boxes are in the same pixel space OCR uses, so highlights line up.
    assert result.image_width == pytest.approx(400 * 300 / 72, abs=1)
    assert first.left == pytest.approx(40 * 300 / 72, abs=6)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("Øጌታችን", "ጌታችን"), ("vበቤተክርስቲያን", "በቤተክርስቲያን"), ("v", ""), ("Ø", ""), ("•", ""), ("ጸሎት", "ጸሎት"), ("Daily", "Daily"), ("3", "3")],
)
def test_bullets_from_symbol_fonts_are_not_letters(raw: str, expected: str) -> None:
    from app.ingestion.page_reader import without_bullet

    assert without_bullet(raw) == expected
