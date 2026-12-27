"""Pack the app for the free host: code, page, live books. Steps: docs/deploy.md

From backend/, after `npm run build` in frontend/:
    .venv/Scripts/python.exe -m scripts.prepare_deploy

The folder deploy/ then holds everything the host builds from. It has its own
PRIVATE Git repository, because it holds book text and page pictures. The PDFs,
the Gemini key and the testers' data never go into it.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

from app.pictures import draw_page
from app.retrieval.live_index import LiveIndex
from app.sources.registry import SourceRegistry
from scripts.build_live_index import OUT as LIVE_INDEX
from scripts.build_live_index import book_file

PROJECT = Path(__file__).resolve().parents[2]
_MARK = "render.yaml"
_CODE = ("backend/Dockerfile", "backend/requirements-server.txt", "backend/constraints.txt", _MARK)


def prepare(project: Path, out: Path) -> list[str]:
    """Returns the live books. Nothing in ``out`` is touched when something is missing."""

    data = project / "backend" / "data"
    index = data / "vectorstore" / LIVE_INDEX.name
    page = project / "frontend" / "dist"
    for needed in (index / "vectors.npy", page / "index.html"):
        if not needed.is_file():
            raise FileNotFoundError(f"{needed} is missing")
    registry = SourceRegistry.load(data / "sources" / "documents.json")
    live = sorted(LiveIndex.load(index).document_ids)
    texts = [path for book in live for path in _book_texts(data, book)]
    pdfs = {book: _checked_pdf(data, registry, book) for book in live}

    _empty(out)
    for name in _CODE:
        shutil.copy(project / name, out)
    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(project / "backend" / "app", out / "app", ignore=skip)
    shutil.copytree(page, out / "page")
    for folder in (data / "sources", index):
        shutil.copytree(folder, out / "data" / folder.relative_to(data))
    for path in texts:
        copy = out / "data" / path.relative_to(data)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, copy)
    for book, pdf in pdfs.items():
        _draw_all(pdf, registry.get(book).page_count, out / "data" / "pictures" / book)
    return live


def _book_texts(data: Path, book: str) -> list[Path]:
    chunks = book_file(data, "processed", book, "chunks.json")
    if chunks is None:
        raise FileNotFoundError(f"{book}: its prepared text is missing")
    positions = book_file(data, "positions", book, "json")
    return [chunks] if positions is None else [chunks, positions]


def _checked_pdf(data: Path, registry: SourceRegistry, book: str) -> Path:
    record = registry.get(book)
    pdf = data / "raw" / record.source_filename
    if not pdf.is_file():
        raise FileNotFoundError(f"{book}: the PDF is missing")
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != record.sha256:
        raise ValueError(f"{book}: the PDF is not the registered one")
    return pdf


def _empty(out: Path) -> None:
    """Remove the last packing but keep its Git history. Refuses any other folder."""

    if out.is_dir() and any(out.iterdir()) and not (out / _MARK).is_file():
        raise ValueError(f"{out} holds something else, so nothing was changed")
    out.mkdir(parents=True, exist_ok=True)
    for item in out.iterdir():
        if item.name == ".git":
            continue
        shutil.rmtree(item) if item.is_dir() else item.unlink()


def _draw_all(pdf: Path, pages: int, folder: Path) -> None:
    folder.mkdir(parents=True)
    for page in range(1, pages + 1):
        picture = draw_page(pdf, page)
        if picture is None:
            raise ValueError(f"{pdf.name}: page {page} is missing")
        (folder / f"{page}.jpg").write_bytes(picture)


if __name__ == "__main__":
    print("Live books:", ", ".join(prepare(PROJECT, PROJECT / "deploy")))
    size = sum(path.stat().st_size for path in (PROJECT / "deploy").rglob("*") if path.is_file())
    print(f"deploy/ is ready, {size / 1_000_000:.0f} MB")
    sys.exit(0)
