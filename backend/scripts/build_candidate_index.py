"""Build a candidate BGE-M3 index with the live books plus new books.

The live index is only read. Its vectors are copied into the candidate store,
then the new books' retrieval units are embedded. Re-running resumes.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\build_candidate_index.py haymanote-abew
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.logging_config import configure_logging  # noqa: E402
from app.preparation.schemas import PreparedChunk, RetrievalUnitDocument  # noqa: E402
from app.retrieval.candidate_index import copy_vectors, embed_missing, prune_document  # noqa: E402
from app.retrieval.embeddings import BGE_M3_MODEL_NAME  # noqa: E402
from app.retrieval.runtime import (  # noqa: E402
    DEFAULT_BGE_M3_VECTOR_STORE_PATH,
    create_bge_m3_service,
    default_bge_m3_model_path,
)
from app.retrieval.store import BGE_M3_COLLECTION_NAME, ChromaVectorStore  # noqa: E402

DATA = BACKEND_ROOT / "data"
CANDIDATE = DATA / "vectorstore" / "bge-m3-candidate"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("books", nargs="+")
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    configure_logging()

    model_path = default_bge_m3_model_path()
    if model_path is None:
        print("The pinned local BGE-M3 copy is missing.")
        return 1
    started = time.perf_counter()
    service = create_bge_m3_service(
        persist_path=CANDIDATE, model_path=model_path, batch_size=args.batch_size
    )
    live = ChromaVectorStore(
        persist_path=DEFAULT_BGE_M3_VECTOR_STORE_PATH,
        collection_name=BGE_M3_COLLECTION_NAME,
        model_name=BGE_M3_MODEL_NAME,
        dimension=service.embedding_provider.dimension,
    )
    copied = copy_vectors(live, service.vector_store)

    embedded: dict[str, int] = {}
    for book in args.books:
        path = DATA / "processed" / "books" / book / "retrieval-units.json"
        units = RetrievalUnitDocument.model_validate_json(path.read_text(encoding="utf-8")).units
        chunks = [
            PreparedChunk(
                chunk_id=unit.chunk_id,
                document_id=unit.document_id,
                page_start=unit.page_start,
                page_end=unit.page_end,
                text=unit.text,
                extraction_method=unit.extraction_method,
                source_quality_score=unit.source_quality_score,
            )
            for unit in units
        ]
        pruned = prune_document(service.vector_store, book, {chunk.chunk_id for chunk in chunks})
        if pruned:
            print(f"{book}: removed {pruned} units that no longer exist")
        embedded[book] = embed_missing(
            service.embedding_provider, service.vector_store, chunks, batch_size=args.batch_size
        )
    print(
        json.dumps(
            {
                "candidate_store": str(CANDIDATE.relative_to(BACKEND_ROOT)),
                "copied_from_live": copied,
                "embedded": embedded,
                "total_vectors": service.vector_store.count,
                "seconds": round(time.perf_counter() - started, 1),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
