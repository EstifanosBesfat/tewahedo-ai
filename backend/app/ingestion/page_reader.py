"""Read one page from its own text when that text is real, otherwise by OCR.

Scanner apps and websites stamp a scan with a little hidden or visible text
(«CamScanner», a web address). That stamp is valid text but not the page's
content, so a page covered by a picture must also contain real Amharic text
before its text layer is trusted.
"""

from __future__ import annotations

from collections.abc import Callable

import pymupdf

from app.ingestion.ocr import OCR_DPI, OCR_LANGUAGE, OcrResult, OcrWord, ocr_page

SCAN_IMAGE_SHARE = 0.5
MIN_ETHIOPIC_LETTERS = 20


def _ethiopic_letters(text: str) -> int:
    return sum("\u1200" <= character <= "\u135a" for character in text)


def _has_page_sized_image(page: pymupdf.Page) -> bool:
    area = abs(page.rect)
    return area > 0 and any(
        abs(pymupdf.Rect(image["bbox"]) & page.rect) / area >= SCAN_IMAGE_SHARE
        for image in page.get_image_info()
    )


def has_real_text(page: pymupdf.Page, text: str) -> bool:
    from app.ingestion.extractor import is_text_usable

    if not is_text_usable(text):
        return False
    if _ethiopic_letters(text) >= MIN_ETHIOPIC_LETTERS:
        return True
    return not _has_page_sized_image(page)


def _words_from_text_layer(page: pymupdf.Page) -> OcrResult:
    scale = OCR_DPI / 72
    words = tuple(
        OcrWord(
            text=text,
            confidence=100.0,
            left=round(left * scale),
            top=round(top * scale),
            right=round(right * scale),
            bottom=round(bottom * scale),
            block=block,
            paragraph=1,
            line=line,
        )
        for left, top, right, bottom, text, block, line, _number in page.get_text("words")
    )
    return OcrResult(
        raw_text=page.get_text("text"),
        lines=(),
        language=OCR_LANGUAGE,
        dpi=OCR_DPI,
        psm=0,
        preprocessing="pdf_text_layer",
        image_width=round(page.rect.width * scale),
        image_height=round(page.rect.height * scale),
        mean_confidence=None,
        words=words,
    )


def read_page(
    page: pymupdf.Page,
    ocr: Callable[[pymupdf.Page], OcrResult] = ocr_page,
) -> tuple[OcrResult, str]:
    """Words with boxes in OCR pixel space, and how they were read."""

    if has_real_text(page, page.get_text("text")):
        return _words_from_text_layer(page), "pymupdf"
    return ocr(page), "ocr"
