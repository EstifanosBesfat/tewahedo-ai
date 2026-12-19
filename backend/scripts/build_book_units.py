"""Build parent chunks and retrieval units for a book read by extract_book.py.

A parallel Ge'ez/Amharic book is built from passages.json (pair_book.py); any
other book from its page records. Writes to data/processed/books/<id>/
(git-ignored, rebuilt from the PDF):

    chunks.json            parent chunks
    retrieval-units.json   units under the same token budget as the other books
    passages.json          parallel books only: Ge'ez text and line boxes

Ordinary books also get data/positions/books/<id>.json for highlighting.

Token counts use the pinned local BGE-M3 tokenizer with the ``passage: ``
prefix, which is how the existing units were budgeted (the E5 tokenizer they
used shares the same XLM-R vocabulary).

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\build_book_units.py haymanote-abew
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.ingestion.book_extraction import load_book_pages  # noqa: E402
from app.preparation.book_document import (  # noqa: E402
    book_to_document,
    book_to_positions,
    page_texts,
)
from app.preparation.passage_chunks import passages_to_document, passages_to_units  # noqa: E402
from app.preparation.retrieval_units import refine_prepared_document  # noqa: E402
from app.retrieval.runtime import default_bge_m3_model_path  # noqa: E402
from app.sources.registry import SourceRegistry  # noqa: E402

DATA = BACKEND_ROOT / "data"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    document_id = argv[0]
    record = SourceRegistry.load(DATA / "sources" / "documents.json").get(document_id)
    extracted_dir = DATA / "extracted" / "books" / document_id
    source = extracted_dir / "passages.json"
    parallel = source.is_file()

    model_dir = default_bge_m3_model_path()
    if model_dir is None:
        print("The pinned local BGE-M3 copy is missing.")
        return 1
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)

    def token_length(text: str) -> int:
        encoded = tokenizer(f"passage: {text}", add_special_tokens=True, truncation=False)
        return len(encoded["input_ids"])

    skipped: list[str] = []
    if parallel:
        passages = json.loads(source.read_text(encoding="utf-8"))["passages"]
        document, skipped = passages_to_document(
            document_id, record.source_filename, record.page_count, passages
        )
        units = passages_to_units(document, token_length)
    else:
        pages = load_book_pages(extracted_dir)
        if len(pages) != record.page_count:
            print(f"Only {len(pages)} of {record.page_count} pages are read. Run extract_book.py first.")
            return 1
        document = book_to_document(document_id, record.source_filename, record.page_count, pages)
        units = refine_prepared_document(document, token_length, page_text=page_texts(pages))
        positions = DATA / "positions" / "books" / f"{document_id}.json"
        positions.parent.mkdir(parents=True, exist_ok=True)
        positions.write_text(
            json.dumps(
                book_to_positions(document_id, record.sha256, pages),
                ensure_ascii=False,
                separators=(",", ":"),
            )
            + "\n",
            encoding="utf-8",
        )

    out_dir = DATA / "processed" / "books" / document_id
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "chunks.json").write_text(document.model_dump_json(indent=1) + "\n", encoding="utf-8")
    (out_dir / "retrieval-units.json").write_text(units.model_dump_json(indent=1) + "\n", encoding="utf-8")
    if parallel:
        shutil.copyfile(source, out_dir / "passages.json")
    lengths = [unit.token_length for unit in units.units]
    print(
        json.dumps(
            {
                "document_id": document_id,
                "parent_chunks": document.chunk_count,
                "skipped_without_amharic": len(skipped),
                "retrieval_units": units.unit_count,
                "max_unit_tokens": max(lengths, default=0),
                "mean_unit_tokens": round(sum(lengths) / len(lengths), 1) if lengths else 0,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
