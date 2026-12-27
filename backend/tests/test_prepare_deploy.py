"""What goes to the free host: everything the live books need, and nothing private."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pymupdf
import pytest

from app.retrieval.live_index import IndexUnit, LiveIndex
from scripts.prepare_deploy import prepare


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    """A small copy of the project, with one live book and one that is not live."""

    project = tmp_path / "project"
    data = project / "backend" / "data"
    records = []
    for name in ("live-book", "not-live"):
        pdf = data / "raw" / f"{name}.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        with pymupdf.open() as document:
            document.new_page()
            document.new_page().insert_text((72, 72), name)
            document.save(pdf)
        _write(data / "processed" / "books" / name / "chunks.json", "[]")
        _write(data / "positions" / f"{name}.json", "{}")
        records.append(
            {
                "document_id": name, "title": name, "title_status": "working",
                "source_filename": f"{name}.pdf",
                "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(), "page_count": 2,
                "authority_category": "book", "source": {},
            }
        )
    _write(data / "sources" / "documents.json", json.dumps({"documents": records}))
    _write(data / "sources" / "corrections.json", '{"corrections": []}')
    _write(data / "private" / "real-questions.txt", "a real person's question")
    unit = IndexUnit(
        chunk_id="live-book:chunk-0001:unit-01", document_id="live-book", page_start=1, page_end=1,
        text="ሜሮን", extraction_method="ocr", source_quality_score=90.0,
    )
    LiveIndex("a-model", [unit], np.ones((1, 2)), {}).save(data / "vectorstore" / "gemini-6-books")
    _write(project / "backend" / "app" / "main.py", "app = 1")
    _write(project / "backend" / "app" / "__pycache__" / "main.pyc", "compiled")
    _write(project / "backend" / ".env", "GEMINI_API_KEY=secret")
    _write(project / "backend" / "Dockerfile", "FROM python")
    _write(project / "backend" / "requirements-server.txt", "fastapi")
    _write(project / "backend" / "constraints.txt", "fastapi==1")
    _write(project / "render.yaml", "services: []")
    _write(project / "frontend" / "dist" / "index.html", "<title>Tewahedo AI</title>")
    return project


def _files(folder: Path) -> set[str]:
    return {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}


def test_only_what_the_live_books_need_is_packed(project: Path, tmp_path: Path) -> None:
    out = tmp_path / "deploy"
    assert prepare(project, out) == ["live-book"]
    assert _files(out) == {
        "Dockerfile",
        "render.yaml",
        "requirements-server.txt",
        "constraints.txt",
        "app/main.py",
        "page/index.html",
        "data/sources/documents.json",
        "data/sources/corrections.json",
        "data/processed/books/live-book/chunks.json",
        "data/positions/live-book.json",
        "data/pictures/live-book/1.jpg",
        "data/pictures/live-book/2.jpg",
        "data/vectorstore/gemini-6-books/units.json",
        "data/vectorstore/gemini-6-books/vectors.npy",
    }


def test_packing_again_removes_old_files_but_keeps_the_history(project: Path, tmp_path: Path) -> None:
    """The folder has its own Git history: that is how an older version comes back."""

    out = tmp_path / "deploy"
    prepare(project, out)
    _write(out / ".git" / "HEAD", "ref: refs/heads/main")
    _write(out / "data" / "pictures" / "removed-book" / "1.jpg", "old")
    prepare(project, out)
    assert "data/pictures/removed-book/1.jpg" not in _files(out)
    assert ".git/HEAD" in _files(out)


def test_a_folder_with_something_else_in_it_is_left_alone(project: Path, tmp_path: Path) -> None:
    _write(tmp_path / "documents" / "letter.txt", "mine")
    with pytest.raises(ValueError, match="documents"):
        prepare(project, tmp_path / "documents")
    assert (tmp_path / "documents" / "letter.txt").read_text(encoding="utf-8") == "mine"


def test_a_changed_pdf_stops_the_packing(project: Path, tmp_path: Path) -> None:
    _write(project / "backend" / "data" / "raw" / "live-book.pdf", "another edition")
    with pytest.raises(ValueError, match="live-book"):
        prepare(project, tmp_path / "deploy")


@pytest.mark.parametrize(
    "missing",
    [
        "backend/data/raw/live-book.pdf",
        "backend/data/processed/books/live-book/chunks.json",
        "backend/data/vectorstore/gemini-6-books/vectors.npy",
        "frontend/dist/index.html",
    ],
)
def test_a_missing_file_stops_the_packing(project: Path, tmp_path: Path, missing: str) -> None:
    (project / missing).unlink()
    with pytest.raises(FileNotFoundError):
        prepare(project, tmp_path / "deploy")
