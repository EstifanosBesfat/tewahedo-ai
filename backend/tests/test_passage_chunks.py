"""Paired passages become parent chunks and token-bounded retrieval units."""

from __future__ import annotations

from app.preparation.passage_chunks import passages_to_document, passages_to_units


def passage(passage_id: str, amh: str, gez: str = "ግዕዝ", pages=(15, 15), confidence=80.0) -> dict:
    return {
        "passage_id": passage_id,
        "document_id": "book",
        "pdf_pages": list(pages),
        "gez_text": gez,
        "amh_text": amh,
        "amh_confidence": confidence,
        "aligned": True,
    }


def test_each_passage_with_amharic_becomes_one_parent_chunk() -> None:
    document, skipped = passages_to_document(
        "book",
        "book.pdf",
        598,
        [
            passage("book:p0015-01", "አማርኛ አንድ", pages=(15, 16)),
            passage("book:p0015-02", "", gez="ግዕዝ ብቻ"),
        ],
    )
    assert [chunk.chunk_id for chunk in document.chunks] == ["book:p0015-01"]
    chunk = document.chunks[0]
    assert (chunk.page_start, chunk.page_end) == (15, 16)
    assert chunk.text == "አማርኛ አንድ"
    assert chunk.extraction_method == "ocr"
    assert chunk.source_quality_score == 80.0
    assert skipped == ["book:p0015-02"]
    assert document.source_page_count == 598


def test_missing_confidence_scores_zero_rather_than_a_guess() -> None:
    document, _ = passages_to_document("book", "book.pdf", 598, [passage("book:p0015-01", "ቃል", confidence=None)])
    assert document.chunks[0].source_quality_score == 0.0


def test_long_passages_split_into_units_within_the_token_limit() -> None:
    words = " ".join(f"ቃል{i}።" for i in range(30))
    document, _ = passages_to_document("book", "book.pdf", 598, [passage("book:p0015-01", words)])
    units = passages_to_units(document, token_length=lambda text: len(text.split()), max_tokens=10)
    assert units.unit_count >= 3
    assert all(unit.token_length <= 10 for unit in units.units)
    assert all(unit.parent_chunk_id == "book:p0015-01" for unit in units.units)
    assert units.units[0].chunk_id == "book:p0015-01:unit-01"
    rebuilt = "".join("".join(unit.text.split()) for unit in units.units)
    assert rebuilt == "".join(words.split())
