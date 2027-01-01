"""Record where each word sits on the page, for highlighting quotes.

Writes ``data/positions/<document_id>.json``. Stored text, chunks, and the
index are not touched. Usage: python -m scripts.record_positions meron ...
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

from app.ingestion.ocr import OcrResult, ocr_page
from app.ingestion.washra import read_washra_page, uses_washra
from app.sources.registry import SourceRegistry

BACKEND_ROOT = Path(__file__).resolve().parents[1]
WORKERS = 2


def page_positions(pdf_page: int, result: OcrResult) -> dict[str, object]:
    """Words in the same line order the extractor used for the stored text."""

    lines: dict[tuple[int, int, int], list] = {}
    for word in result.words:
        lines.setdefault((word.block, word.paragraph, word.line), []).append(word)
    ordered = sorted(
        lines.values(),
        key=lambda words: (min(w.top for w in words), min(w.left for w in words)),
    )
    return {
        "pdf_page": pdf_page,
        "image_size": [result.image_width, result.image_height],
        "lines": [
            [[w.text, w.left, w.top, w.right, w.bottom] for w in words] for words in ordered
        ],
    }


def _read_page(path: Path, pdf_page: int) -> dict[str, object]:
    # Each worker opens its own document: PyMuPDF documents are not shared safely.
    with pymupdf.open(path) as document:
        page = document[pdf_page - 1]
        read = read_washra_page if uses_washra(page) else ocr_page
        return page_positions(pdf_page, read(page))


def main(document_ids: list[str]) -> None:
    registry = SourceRegistry.load(BACKEND_ROOT / "data" / "sources" / "documents.json")
    out_dir = BACKEND_ROOT / "data" / "positions"
    out_dir.mkdir(parents=True, exist_ok=True)
    for document_id in document_ids:
        record = registry.get(document_id)
        path = BACKEND_ROOT / "data" / "raw" / record.source_filename
        numbers = range(1, record.page_count + 1)
        with ThreadPoolExecutor(WORKERS) as pool:
            pages = list(pool.map(lambda number: _read_page(path, number), numbers))
        body = {"document_id": document_id, "sha256": record.sha256, "pages": pages}
        target = out_dir / f"{document_id}.json"
        temporary = target.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(body, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
        print(document_id, len(pages), "pages")


if __name__ == "__main__":
    main(sys.argv[1:])
