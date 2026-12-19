"""Resumable, layout-aware OCR of a whole book.

Each finished page is written to ``<out>/pages/NNNN.json`` at once (through a
temporary file), so an interrupted run resumes where it stopped and a crash
on one page does not lose the others. The source PDF is never modified.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pymupdf

from app.ingestion.layout import BookLayout, PageLayout, layout_page
from app.ingestion.ocr import OcrResult, ocr_page
from app.ingestion.page_reader import read_page

logger = logging.getLogger("tewahedo.ingestion")

PageOcr = Callable[[pymupdf.Page], OcrResult]


def page_record(
    pdf_page: int,
    result: OcrResult,
    layout: PageLayout,
    index: bool,
    seconds: float,
    method: str = "ocr",
) -> dict[str, Any]:
    return {
        "pdf_page": pdf_page,
        "kind": layout.kind,
        "index": index,
        "method": method,
        "image_size": [result.image_width, result.image_height],
        "ocr": {
            "language": result.language,
            "dpi": result.dpi,
            "psm": result.psm,
            "preprocessing": result.preprocessing,
            "mean_confidence": result.mean_confidence,
            "seconds": round(seconds, 2),
        },
        "gutter": layout.gutter,
        "header_text": layout.header_text,
        "printed_page_label_ocr": layout.printed_page_label,
        "flags": list(layout.flags),
        "dropped_words": list(layout.dropped_words),
        "columns": [
            {
                "index": column.index,
                "language": column.language,
                "lines": [
                    {
                        "text": line.text,
                        "confidence": line.confidence,
                        "box": [line.left, line.top, line.right, line.bottom],
                        "words": [[w.text, w.left, w.top, w.right, w.bottom] for w in line.words],
                    }
                    for line in column.lines
                ],
            }
            for column in layout.columns
        ],
    }


def extract_book_pages(
    pdf_path: Path,
    book: BookLayout,
    out_dir: Path,
    ocr: PageOcr | None = None,
    first: int = 1,
    last: int | None = None,
) -> dict[str, Any]:
    run_ocr = ocr or ocr_page
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    written = skipped = 0
    failed: dict[int, str] = {}
    with pymupdf.open(pdf_path) as document:
        final = min(last or document.page_count, document.page_count)
        for pdf_page in range(first, final + 1):
            target = pages_dir / f"{pdf_page:04d}.json"
            if target.exists():
                skipped += 1
                continue
            profile = book.profile_for(pdf_page)
            started = time.perf_counter()
            try:
                result, method = read_page(document[pdf_page - 1], ocr=run_ocr)
            except Exception as exc:  # one bad page must not stop the book
                failed[pdf_page] = type(exc).__name__
                logger.exception("OCR failed on page %d", pdf_page)
                continue
            layout = layout_page(result.words, result.image_width, result.image_height, profile)
            record = page_record(
                pdf_page, result, layout, profile.index, time.perf_counter() - started, method
            )
            temporary = target.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
            temporary.replace(target)
            written += 1
            logger.info("page %d done (%s, flags %s)", pdf_page, layout.kind, list(layout.flags))
    return {"pages_written": written, "pages_skipped": skipped, "failed_pages": failed}


def load_book_pages(out_dir: Path) -> list[dict[str, Any]]:
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((out_dir / "pages").glob("*.json"))
    ]
