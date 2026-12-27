"""What goes into the server's image: every live book, complete, and nothing else."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from app.retrieval.embeddings import BGE_M3_MODEL_NAME
from app.retrieval.store import BGE_M3_COLLECTION_NAME, ChromaVectorStore, stored_document_ids
from scripts.collect_live_books import INDEX, collect
from tests.test_bge_m3 import _chunk


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture()
def data(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    records = []
    for name in ("10commandments", "not-live"):
        _write(data / "raw" / f"{name}.pdf", name)
        _write(data / "processed" / "books" / name / "chunks.json", "[]")
        _write(data / "positions" / f"{name}.json", "{}")
        records.append(
            {
                "document_id": name,
                "title": name,
                "title_status": "working",
                "source_filename": f"{name}.pdf",
                "sha256": hashlib.sha256(name.encode()).hexdigest(),
                "page_count": 1,
                "authority_category": "book",
                "source": {},
            }
        )
    _write(data / "sources" / "documents.json", json.dumps({"documents": records}))
    _write(data / "sources" / "corrections.json", "[]")
    _write(data / "private" / "real-questions.txt", "a real person's question")
    ChromaVectorStore(data / INDEX, BGE_M3_COLLECTION_NAME, BGE_M3_MODEL_NAME, 2).upsert(
        [_chunk("10commandments:unit-1")], [[1.0, 0.0]]
    )
    return data


def _files(folder: Path) -> set[str]:
    found = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
    return {name for name in found if not name.startswith("vectorstore/")}


def test_only_live_books_are_copied(data: Path, tmp_path: Path) -> None:
    collect(data, tmp_path / "out")
    assert _files(tmp_path / "out") == {
        "raw/10commandments.pdf",
        "processed/books/10commandments/chunks.json",
        "positions/10commandments.json",
        "sources/documents.json",
        "sources/corrections.json",
    }
    assert stored_document_ids(tmp_path / "out" / INDEX) == {"10commandments"}


def test_a_changed_pdf_stops_the_build(data: Path, tmp_path: Path) -> None:
    _write(data / "raw" / "10commandments.pdf", "another edition")
    with pytest.raises(ValueError, match="10commandments"):
        collect(data, tmp_path / "out")


@pytest.mark.parametrize("missing", ["raw/10commandments.pdf", "processed/books/10commandments/chunks.json"])
def test_a_missing_file_stops_the_build(data: Path, tmp_path: Path, missing: str) -> None:
    (data / missing).unlink()
    with pytest.raises(FileNotFoundError, match="10commandments"):
        collect(data, tmp_path / "out")


def test_an_empty_index_stops_the_build(data: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no books"):
        collect(tmp_path / "empty", tmp_path / "out")
