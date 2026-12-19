"""Read one page from its own text when that text is real, otherwise by OCR.

Scanner apps and websites stamp a scan with a little hidden or visible text
(«CamScanner», a web address). That stamp is valid text but not the page's
content, so a page covered by a picture must also contain real Amharic text
before its text layer is trusted.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace

import pymupdf

from app.ingestion.layout import estimate_fold
from app.ingestion.ocr import OCR_DPI, OCR_LANGUAGE, OcrResult, OcrWord, ocr_page

SCAN_IMAGE_SHARE = 0.5
MIN_ETHIOPIC_LETTERS = 20
# Word and PowerPoint bullets come out as a letter of a symbol font: «v», «Ø», «q».
_BULLET = r"[A-Za-zØ•§·▪\uf000-\uf0ff]"
_BULLET_RE = re.compile(rf"^{_BULLET}(?=[\u1200-\u137c]|$)")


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


def without_bullet(text: str) -> str:
    return _BULLET_RE.sub("", text)


def _words_from_text_layer(page: pymupdf.Page) -> OcrResult:
    scale = OCR_DPI / 72
    words = tuple(
        OcrWord(
            text=without_bullet(text),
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
        if without_bullet(text)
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


def ocr_spread(
    page: pymupdf.Page, ocr: Callable[..., OcrResult] = ocr_page
) -> OcrResult:
    """OCR two book pages in one scan separately.

    Reading the whole scan at once lets OCR join a line of the left page to
    the line beside it. The first pass only finds the fold.
    """

    whole = ocr(page)
    fold = estimate_fold(whole.words, whole.image_width)
    if fold is None:
        return whole
    share = fold / whole.image_width
    left, right = ocr(page, x_range=(0.0, share)), ocr(page, x_range=(share, 1.0))
    first_block = max((word.block for word in left.words), default=0) + 1
    words = left.words + tuple(
        replace(word, block=word.block + first_block) for word in right.words
    )
    confidences = [word.confidence for word in words if word.confidence >= 0]
    return replace(
        whole,
        raw_text=left.raw_text + right.raw_text,
        lines=left.lines + right.lines,
        words=words,
        mean_confidence=sum(confidences) / len(confidences) if confidences else None,
    )


def read_page(
    page: pymupdf.Page,
    ocr: Callable[[pymupdf.Page], OcrResult] = ocr_page,
) -> tuple[OcrResult, str]:
    """Words with boxes in OCR pixel space, and how they were read."""

    if has_real_text(page, page.get_text("text")):
        return _words_from_text_layer(page), "pymupdf"
    return ocr(page), "ocr"
