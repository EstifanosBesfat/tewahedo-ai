"""Export a book's retrieval units for embedding on a GPU notebook.

Writes data/exports/<id>-units.jsonl (one {"id", "text"} per line) and a
manifest with the unit file hash and the pinned model revision. See
docs/gpu-embedding.md for the notebook steps.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\export_units.py haymanote-abew
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DATA = BACKEND_ROOT / "data"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    book = argv[0]
    source = DATA / "processed" / "books" / book / "retrieval-units.json"
    units = json.loads(source.read_text(encoding="utf-8"))["units"]
    out_dir = DATA / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({"id": u["chunk_id"], "text": u["text"]}, ensure_ascii=False) for u in units]
    (out_dir / f"{book}-units.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    manifest = {
        "book": book,
        "units": len(units),
        "units_file_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "model": "BAAI/bge-m3",
        "model_revision": MODEL_REVISION,
        "encode": {"normalize_embeddings": True, "prompt": "", "max_seq_length": 8192},
    }
    (out_dir / f"{book}-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
