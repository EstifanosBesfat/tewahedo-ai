"""Turn paired Ge'ez/Amharic passages into the shared chunk and unit format.

The Amharic translation is the evidence the answer model reads, so it is the
parent chunk text. The Ge'ez stays in the passage file for display and is
never sent for free translation. Line breaks from the scan are kept: lines
often break mid-word, and joining them blindly would also merge real word
pairs, so repairing wraps is left to a measured change.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from app.preparation.retrieval_units import DEFAULT_MAX_TOKENS, refine_prepared_document
from app.preparation.schemas import (
    ChunkingConfig,
    PreparedChunk,
    PreparedDocument,
    RetrievalUnitDocument,
)


def passages_to_document(
    document_id: str,
    source_filename: str,
    page_count: int,
    passages: Sequence[dict],
) -> tuple[PreparedDocument, list[str]]:
    """One parent chunk per passage with Amharic text; list the ones skipped.

    ``source_quality_score`` holds the passage's mean Amharic OCR confidence
    (0-100), or 0 when it is unknown.
    """

    chunks: list[PreparedChunk] = []
    skipped: list[str] = []
    for passage in passages:
        text = str(passage.get("amh_text") or "").strip()
        if not text:
            skipped.append(str(passage["passage_id"]))
            continue
        confidence = passage.get("amh_confidence")
        chunks.append(
            PreparedChunk(
                chunk_id=str(passage["passage_id"]),
                document_id=document_id,
                page_start=int(passage["pdf_pages"][0]),
                page_end=int(passage["pdf_pages"][1]),
                text=text,
                extraction_method="ocr",
                source_quality_score=float(confidence) if confidence is not None else 0.0,
            )
        )
    document = PreparedDocument(
        document_id=document_id,
        source_filename=source_filename,
        source_page_count=page_count,
        chunking=ChunkingConfig(target_chars=1200, overlap_chars=0),
        chunk_count=len(chunks),
        chunks=chunks,
    )
    return document, skipped


def passages_to_units(
    document: PreparedDocument,
    token_length: Callable[[str], int],
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> RetrievalUnitDocument:
    """Split parents into units under the same token budget as the other books."""

    return refine_prepared_document(document, token_length, max_tokens=max_tokens)
