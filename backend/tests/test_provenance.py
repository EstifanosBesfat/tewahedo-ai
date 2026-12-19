"""Provenance integrity on the real corpus files.

Every chunk and retrieval unit must trace back to a registered PDF, to pages
that exist, and to text that is really on those pages. These tests read the
committed JSON only. PDF hash checks run when the PDFs are on disk, and the
index check runs when the local vector store exists.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from app.sources.registry import SourceRegistry

BACKEND = Path(__file__).resolve().parents[1]
DATA = BACKEND / "data"
REGISTRY = SourceRegistry.load(DATA / "sources" / "documents.json")
INDEXED = ["10commandments", "meron", "halewotegziabher"]


def squeeze(text: str) -> str:
    """Drop all whitespace.

    The chunker rejoins split sentences with a space, so «ብሏል፡፡"» in the scan
    can become «ብሏል፡፡ "» in a chunk. Characters must match exactly; spaces may
    not. Quote checks and PDF highlighting must compare the same way.
    """

    return "".join(text.split())


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def page_texts(document_id: str) -> dict[int, str]:
    extracted = load(DATA / "extracted" / f"{document_id}.json")
    return {int(page["page_number"]): page["text"] for page in extracted["pages"]}


@pytest.mark.parametrize("document_id", INDEXED)
def test_extraction_matches_its_registry_record(document_id: str) -> None:
    record = REGISTRY.get(document_id)
    extracted = load(DATA / "extracted" / f"{document_id}.json")
    assert extracted["filename"] == record.source_filename
    assert extracted["page_count"] == record.page_count
    assert "quality_summary" in extracted, "extraction predates the current extractor"
    assert all("quality" in page for page in extracted["pages"])


@pytest.mark.parametrize("document_id", INDEXED)
def test_every_chunk_is_on_its_pages(document_id: str) -> None:
    record = REGISTRY.get(document_id)
    chunks = load(DATA / "processed" / f"{document_id}.chunks.json")
    assert chunks["document_id"] == document_id
    assert chunks["source_filename"] == record.source_filename
    pages = page_texts(document_id)
    missing = []
    for chunk in chunks["chunks"]:
        assert 1 <= chunk["page_start"] <= chunk["page_end"] <= record.page_count
        haystack = squeeze(
            " ".join(pages[n] for n in range(chunk["page_start"], chunk["page_end"] + 1))
        )
        for paragraph in chunk["text"].split("\n\n"):
            if squeeze(paragraph) not in haystack:
                missing.append(chunk["chunk_id"])
                break
    assert missing == []


@pytest.mark.parametrize("document_id", INDEXED)
def test_every_unit_is_inside_its_parent(document_id: str) -> None:
    parents = {
        chunk["chunk_id"]: chunk
        for chunk in load(DATA / "processed" / f"{document_id}.chunks.json")["chunks"]
    }
    units = load(DATA / "processed" / f"{document_id}.retrieval-units.json")["units"]
    outside = []
    for unit in units:
        parent = parents[unit["parent_chunk_id"]]
        assert unit["chunk_id"].startswith(f"{unit['parent_chunk_id']}:unit-")
        assert parent["page_start"] <= unit["page_start"] <= unit["page_end"] <= parent["page_end"]
        parent_text = squeeze(parent["text"])
        for paragraph in unit["text"].split("\n\n"):
            if squeeze(paragraph) not in parent_text:
                outside.append(unit["chunk_id"])
                break
    assert outside == []


def test_registered_pdfs_match_their_hashes() -> None:
    raw = DATA / "raw"
    problems = REGISTRY.verify_files(raw)
    tracked_missing = {
        document_id
        for document_id, problem in problems.items()
        if problem == "file_missing" and document_id not in INDEXED
    }
    # PDFs kept outside git may be absent on another machine; indexed ones may not.
    assert {k: v for k, v in problems.items() if k not in tracked_missing} == {}


def test_index_holds_exactly_the_registered_units() -> None:
    store = DATA / "vectorstore" / "bge-m3-units" / "chroma.sqlite3"
    if not store.is_file():
        pytest.skip("local vector store is not present")
    expected = {
        unit["chunk_id"]
        for document_id in INDEXED
        for unit in load(DATA / "processed" / f"{document_id}.retrieval-units.json")["units"]
    }
    with sqlite3.connect(f"file:{store.as_posix()}?mode=ro", uri=True) as connection:
        stored = {
            row[0]
            for row in connection.execute(
                "select string_value from embedding_metadata where key = 'chunk_id'"
            )
        }
        documents = {
            row[0]
            for row in connection.execute(
                "select string_value from embedding_metadata where key = 'document_id'"
            )
        }
    assert stored == expected
    assert documents <= {record.document_id for record in REGISTRY.documents}


REBUILT_BOOKS = ["tselot-slides", "yeniseha-hiywet", "semaetinet-ayamlitachu"]


def rebuilt(document_id: str) -> tuple[dict, dict, list[dict]]:
    """Chunks, positions and page records, or skip where the book is not built."""

    from app.ingestion.book_extraction import load_book_pages

    chunks = DATA / "processed" / "books" / document_id / "chunks.json"
    positions = DATA / "positions" / "books" / f"{document_id}.json"
    if not chunks.is_file() or not positions.is_file():
        pytest.skip(f"{document_id} is not built on this machine")
    return load(chunks), load(positions), load_book_pages(DATA / "extracted" / "books" / document_id)


@pytest.mark.parametrize("document_id", REBUILT_BOOKS)
def test_rebuilt_book_passages_are_on_their_pages(document_id: str) -> None:
    from app.preparation.book_document import page_texts

    chunks, positions, records = rebuilt(document_id)
    record = REGISTRY.get(document_id)
    assert len(records) == record.page_count
    assert positions["sha256"] == record.sha256
    texts = page_texts(records)
    for chunk in chunks["chunks"]:
        pages = range(chunk["page_start"], chunk["page_end"] + 1)
        haystack = squeeze(" ".join(texts.get(page, "") for page in pages))
        for paragraph in chunk["text"].split("\n\n"):
            assert squeeze(paragraph) in haystack, chunk["chunk_id"]


@pytest.mark.parametrize("document_id", REBUILT_BOOKS)
def test_rebuilt_book_quotes_can_be_highlighted(document_id: str) -> None:
    from app.sources.positions import PositionStore

    chunks, _positions, _records = rebuilt(document_id)
    store = PositionStore(DATA / "positions")
    sha256 = REGISTRY.get(document_id).sha256
    for chunk in chunks["chunks"][::10]:
        quote = max(chunk["text"].split("\n\n"), key=len)[:80]
        pages = (chunk["page_start"], chunk["page_end"])
        assert store.locate(document_id, sha256, pages, quote), chunk["chunk_id"]
