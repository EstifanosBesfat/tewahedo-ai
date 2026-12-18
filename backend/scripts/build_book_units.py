"""Build parent chunks and retrieval units for a paired parallel book.

Reads data/extracted/books/<id>/passages.json (from pair_book.py) and writes
to data/processed/books/<id>/ (git-ignored, rebuilt from the PDF):

    chunks.json            parent chunks: one per passage with Amharic text
    retrieval-units.json   units under the same token budget as the other books
    passages.json          the passages with Ge'ez text and line boxes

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

from app.preparation.passage_chunks import passages_to_document, passages_to_units  # noqa: E402
from app.retrieval.runtime import default_bge_m3_model_path  # noqa: E402
from app.sources.registry import SourceRegistry  # noqa: E402

DATA = BACKEND_ROOT / "data"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    document_id = argv[0]
    record = SourceRegistry.load(DATA / "sources" / "documents.json").get(document_id)
    source = DATA / "extracted" / "books" / document_id / "passages.json"
    passages = json.loads(source.read_text(encoding="utf-8"))["passages"]

    model_dir = default_bge_m3_model_path()
    if model_dir is None:
        print("The pinned local BGE-M3 copy is missing.")
        return 1
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)

    def token_length(text: str) -> int:
        encoded = tokenizer(f"passage: {text}", add_special_tokens=True, truncation=False)
        return len(encoded["input_ids"])

    document, skipped = passages_to_document(
        document_id, record.source_filename, record.page_count, passages
    )
    units = passages_to_units(document, token_length)

    out_dir = DATA / "processed" / "books" / document_id
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "chunks.json").write_text(document.model_dump_json(indent=1) + "\n", encoding="utf-8")
    (out_dir / "retrieval-units.json").write_text(units.model_dump_json(indent=1) + "\n", encoding="utf-8")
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
