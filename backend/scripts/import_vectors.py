"""Import GPU-embedded vectors into the candidate index after checks.

Expects data/exports/<id>-vectors.npy and <id>-ids.json from the notebook in
docs/gpu-embedding.md. Refuses the import when the units changed since
export, the ids differ, the shapes are wrong, or a local spot check shows a
different model. Nothing is written when a check fails.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\import_vectors.py haymanote-abew
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import numpy as np  # noqa: E402

from app.preparation.schemas import PreparedChunk, RetrievalUnitDocument  # noqa: E402
from app.retrieval.candidate_index import prune_document  # noqa: E402
from app.retrieval.runtime import create_bge_m3_service, default_bge_m3_model_path  # noqa: E402
from app.retrieval.vector_import import VectorImportError, import_vectors  # noqa: E402

DATA = BACKEND_ROOT / "data"
CANDIDATE = DATA / "vectorstore" / "bge-m3-candidate"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    book = argv[0]
    exports = DATA / "exports"
    source = DATA / "processed" / "books" / book / "retrieval-units.json"
    manifest = json.loads((exports / f"{book}-manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != manifest["units_file_sha256"]:
        print("The units changed since export. Export and embed again.")
        return 1
    units = [
        PreparedChunk(
            chunk_id=u.chunk_id,
            document_id=u.document_id,
            page_start=u.page_start,
            page_end=u.page_end,
            text=u.text,
            extraction_method=u.extraction_method,
            source_quality_score=u.source_quality_score,
        )
        for u in RetrievalUnitDocument.model_validate_json(source.read_text(encoding="utf-8")).units
    ]
    ids = json.loads((exports / f"{book}-ids.json").read_text(encoding="utf-8"))
    vectors = np.load(exports / f"{book}-vectors.npy")
    service = create_bge_m3_service(persist_path=CANDIDATE, model_path=default_bge_m3_model_path())
    try:
        report = import_vectors(service.vector_store, units, ids, vectors, service.embedding_provider)
    except VectorImportError as exc:
        print(f"Import refused: {exc}")
        return 1
    removed = prune_document(service.vector_store, book, {u.chunk_id for u in units})
    report["removed_stale"] = removed
    report["total_vectors"] = service.vector_store.count
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
