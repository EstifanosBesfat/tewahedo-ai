"""Copy an index into a new folder, leaving some books out. Read-only on the source.

Vectors are copied, not re-embedded, so every remaining book keeps exactly
the vectors that were evaluated. Refuses to write into an existing index.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\copy_index_without.py \\
        data\\vectorstore\\bge-m3-candidate data\\vectorstore\\bge-m3-6-books haymanote-abew
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.retrieval.candidate_index import copy_vectors, prune_document  # noqa: E402
from app.retrieval.embeddings import BGE_M3_MODEL_NAME  # noqa: E402
from app.retrieval.store import BGE_M3_COLLECTION_NAME, ChromaVectorStore  # noqa: E402

DIMENSION = 1024


def store(path: Path) -> ChromaVectorStore:
    return ChromaVectorStore(
        persist_path=path,
        collection_name=BGE_M3_COLLECTION_NAME,
        model_name=BGE_M3_MODEL_NAME,
        dimension=DIMENSION,
    )


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    source_path, target_path = (Path(a) if Path(a).is_absolute() else BACKEND_ROOT / a for a in argv[:2])
    excluded = argv[2:]
    if not (source_path / "chroma.sqlite3").is_file():
        print(f"No index at {source_path}.")
        return 1
    if target_path.exists():
        print(f"{target_path} already exists; choose a new folder.")
        return 1
    source, target = store(source_path), store(target_path)
    copied = copy_vectors(source, target)
    removed = {book: prune_document(target, book, keep=set()) for book in excluded}
    counts: dict[str, int] = {}
    for metadata in target._collection.get(include=["metadatas"])["metadatas"]:
        counts[metadata["document_id"]] = counts.get(metadata["document_id"], 0) + 1
    print(json.dumps({"copied": copied, "removed": removed, "total": target.count, "by_book": counts}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
