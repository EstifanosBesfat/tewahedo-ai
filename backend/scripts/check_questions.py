"""Report where each question's source passage ranks in an index. Read-only.

Works for draft or gold question files with ``relevant_chunk_ids``. Uses the
production search path (top 20 units, collapsed to parents). Prints only;
it writes nothing, so a draft check never looks like a frozen result.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\check_questions.py \\
        data\\evaluation\\haymanote-abew-draft-questions.json --store data\\vectorstore\\bge-m3-candidate
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.retrieval.evaluation import collapse_units_to_parents  # noqa: E402
from app.retrieval.runtime import (  # noqa: E402
    DEFAULT_BGE_M3_VECTOR_STORE_PATH,
    create_bge_m3_service,
    default_bge_m3_model_path,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("questions", type=Path)
    parser.add_argument("--store", type=Path, default=DEFAULT_BGE_M3_VECTOR_STORE_PATH)
    parser.add_argument("--width", type=int, default=10)
    args = parser.parse_args()
    store = args.store if args.store.is_absolute() else BACKEND_ROOT / args.store
    data = json.loads(args.questions.read_text(encoding="utf-8"))
    service = create_bge_m3_service(persist_path=store, model_path=default_bge_m3_model_path())
    hits_at = {1: 0, 3: 0, 5: 0}
    print(f"status: {data.get('status', 'unknown')}; index: {store.name} ({service.vector_store.count} units)")
    for question in data["questions"]:
        hits = service.search(question["question"], top_k=40)
        parents = collapse_units_to_parents([hit.chunk_id for hit in hits], width=args.width)
        relevant = set(question["relevant_chunk_ids"])
        rank = next((i for i, parent in enumerate(parents, start=1) if parent in relevant), None)
        for cutoff in hits_at:
            if rank is not None and rank <= cutoff:
                hits_at[cutoff] += 1
        print(f"{question['question_id']}: rank {rank if rank else f'>{args.width}'}; top 3: {parents[:3]}")
    total = len(data["questions"])
    print(f"Recall@1/3/5: {hits_at[1]}/{hits_at[3]}/{hits_at[5]} of {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
