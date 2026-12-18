"""Write a pooled-judging packet: the top passages for each question.

In a long book the same teaching appears in many passages, so one labelled
passage per question undercounts. A reviewer reads each question's top
passages and marks every one that answers it; those marks become the gold
relevance labels. Read-only against the index.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\pool_for_review.py \\
        data\\evaluation\\haymanote-abew-draft-questions.json \\
        --store data\\vectorstore\\bge-m3-candidate --out data\\evaluation\\haymanote-abew-pooled-review.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.answers.live import REGISTRY_PATH, corpus_paths  # noqa: E402
from app.answers.passages import ParentCorpus  # noqa: E402
from app.retrieval.evaluation import collapse_units_to_parents  # noqa: E402
from app.retrieval.runtime import create_bge_m3_service, default_bge_m3_model_path  # noqa: E402
from app.sources.registry import SourceRegistry  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("questions", type=Path)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--depth", type=int, default=5)
    args = parser.parse_args()
    root = BACKEND_ROOT
    store = args.store if args.store.is_absolute() else root / args.store
    out = args.out if args.out.is_absolute() else root / args.out
    data = json.loads(args.questions.read_text(encoding="utf-8"))
    corpus = ParentCorpus.load_many(corpus_paths(SourceRegistry.load(REGISTRY_PATH)))
    service = create_bge_m3_service(persist_path=store, model_path=default_bge_m3_model_path())

    lines = [
        "# Pooled relevance review",
        "",
        f"Questions: `{args.questions.name}` ({data.get('status', 'unknown')}). Index: `{store.name}`.",
        "",
        "For each question, mark every passage that answers it: write **yes**, **partly**, or "
        "**no** after `Judgement:`. Open the PDF page if the OCR text is unclear. Your marks "
        "become the gold labels; nothing is counted until you fill them in.",
        "",
    ]
    for question in data["questions"]:
        hits = service.search(question["question"], top_k=40)
        parents = collapse_units_to_parents([hit.chunk_id for hit in hits], width=args.depth)
        labelled = set(question.get("relevant_chunk_ids", []))
        lines += [f"## {question['question_id']}: {question['question']}", ""]
        for rank, parent_id in enumerate(parents, start=1):
            record = corpus.record(parent_id)
            note = " (the draft's labelled passage)" if parent_id in labelled else ""
            lines += [
                f"### {rank}. `{parent_id}`, PDF page {record['page_start']}{note}",
                "",
                "```text",
                str(record["text"]),
                "```",
                "",
                "Judgement: ",
                "",
            ]
        missing = labelled - set(parents)
        if missing:
            lines += [f"Labelled passage not in the top {args.depth}: {', '.join(sorted(missing))}", ""]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out.relative_to(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
