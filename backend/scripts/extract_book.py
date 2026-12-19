"""OCR a registered book page by page with its column layout. Resumable.

Output goes to data/extracted/books/<document_id>/ (kept out of git). Run it
again after an interruption and it continues with the missing pages.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\extract_book.py haymanote-abew
    .\\.venv\\Scripts\\python.exe scripts\\extract_book.py haymanote-abew --first 14 --last 40
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.ingestion.book_extraction import extract_book_pages  # noqa: E402
from app.ingestion.layout import BookLayout  # noqa: E402
from app.logging_config import configure_logging  # noqa: E402
from app.sources.registry import SourceRegistry  # noqa: E402

DATA = BACKEND_ROOT / "data"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("document_id")
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=None)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    configure_logging()
    if args.workers > 1:
        # One Tesseract thread per page; otherwise the workers fight for the CPU.
        os.environ.setdefault("OMP_THREAD_LIMIT", "1")

    registry = SourceRegistry.load(DATA / "sources" / "documents.json")
    record = registry.get(args.document_id)
    if record.layout_file is None:
        print(f"{args.document_id} has no layout file in the registry.")
        return 1
    problems = registry.verify_files(DATA / "raw")
    if args.document_id in problems:
        print(f"PDF check failed: {problems[args.document_id]}")
        return 1

    book = BookLayout.load(BACKEND_ROOT / record.layout_file)
    out_dir = DATA / "extracted" / "books" / args.document_id
    started = time.perf_counter()
    summary = extract_book_pages(
        DATA / "raw" / record.source_filename, book, out_dir, first=args.first, last=args.last,
        workers=args.workers,
    )
    summary["seconds"] = round(time.perf_counter() - started, 1)
    summary["sha256"] = record.sha256
    (out_dir / "run-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if summary["failed_pages"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
