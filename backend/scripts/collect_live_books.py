"""Copy the live books, and nothing else, into the server's image. Used by the Dockerfile.

The search index decides which books are live. A missing or changed file stops
the build, so a book can never go live without its page pictures.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

from app.answers.live import BACKEND_ROOT, LIVE_VECTOR_STORE_PATH
from app.retrieval.store import stored_document_ids
from app.sources.registry import SourceRegistry

INDEX = LIVE_VECTOR_STORE_PATH.relative_to(BACKEND_ROOT / "data")


def collect(data: Path, out: Path) -> list[str]:
    live = sorted(stored_document_ids(data / INDEX))
    if not live:
        raise ValueError(f"no books in {data / INDEX}")
    registry = SourceRegistry.load(data / "sources" / "documents.json")
    for document_id in live:
        record = registry.get(document_id)
        pdf = Path("raw") / record.source_filename
        chunks = _existing(
            data,
            Path("processed") / f"{document_id}.chunks.json",
            Path("processed") / "books" / document_id / "chunks.json",
        )
        if chunks is None or not (data / pdf).is_file():
            raise FileNotFoundError(f"{document_id}: the PDF or its prepared text is missing")
        if hashlib.sha256((data / pdf).read_bytes()).hexdigest() != record.sha256:
            raise ValueError(f"{document_id}: the PDF is not the registered one")
        positions = _existing(
            data,
            Path("positions") / f"{document_id}.json",
            Path("positions") / "books" / f"{document_id}.json",
        )
        for path in (pdf, chunks, positions):
            if path is not None:
                (out / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(data / path, out / path)
    shutil.copytree(data / "sources", out / "sources")
    shutil.copytree(data / INDEX, out / INDEX)
    return live


def _existing(data: Path, *choices: Path) -> Path | None:
    return next((path for path in choices if (data / path).is_file()), None)


if __name__ == "__main__":
    print("Live books:", ", ".join(collect(BACKEND_ROOT / "data", Path(sys.argv[1]))))
