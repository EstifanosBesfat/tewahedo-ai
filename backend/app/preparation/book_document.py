"""Chunks and highlight positions for an ordinary (not parallel) book.

Both are built from the same page records in the same reading order, so a
quote found in a chunk can always be located on the page.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import fmean
from typing import Any

from app.ingestion.processing import assess_quality
from app.preparation.chunker import prepare_document
from app.preparation.schemas import PreparedDocument


def _page_lines(record: dict[str, Any]) -> list[dict[str, Any]]:
    return [line for column in record["columns"] for line in column["lines"]]


def page_texts(records: Sequence[dict[str, Any]]) -> dict[int, str]:
    return {
        record["pdf_page"]: "\n".join(line["text"] for line in _page_lines(record))
        for record in records
        if record["index"]
    }


def book_to_document(
    document_id: str,
    source_filename: str,
    page_count: int,
    records: Sequence[dict[str, Any]],
) -> PreparedDocument:
    texts = page_texts(records)
    pages = []
    for record in sorted(records, key=lambda item: item["pdf_page"]):
        if not record["index"]:
            continue
        method = record.get("method", "ocr")
        lines = _page_lines(record)
        confidence = fmean(line["confidence"] for line in lines) if lines and method == "ocr" else None
        text = texts[record["pdf_page"]]
        quality = assess_quality(text, confidence, 0)
        pages.append(
            {
                "page_number": record["pdf_page"],
                "text": text,
                "extraction_method": method,
                "quality": {"score": quality.score},
            }
        )
    prepared = prepare_document({"filename": source_filename, "page_count": page_count, "pages": pages})
    chunks = [
        chunk.model_copy(
            update={"document_id": document_id, "chunk_id": f"{document_id}:chunk-{index:04d}"}
        )
        for index, chunk in enumerate(prepared.chunks, start=1)
    ]
    return prepared.model_copy(update={"document_id": document_id, "chunks": chunks})


def book_to_positions(
    document_id: str, sha256: str, records: Sequence[dict[str, Any]]
) -> dict[str, Any]:
    """The file format ``PositionStore`` reads, for the indexed pages."""

    return {
        "document_id": document_id,
        "sha256": sha256,
        "pages": [
            {
                "pdf_page": record["pdf_page"],
                "image_size": record["image_size"],
                "lines": [line["words"] for line in _page_lines(record)],
            }
            for record in records
            if record["index"]
        ],
    }
