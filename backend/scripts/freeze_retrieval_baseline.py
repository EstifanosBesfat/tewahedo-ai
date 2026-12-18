"""Freeze the retrieval baseline on the live index, read-only.

Runs every ground-truth-v3 question through the production search path
(RetrievalService.search: BGE-M3 dense, top 20 units, URL-only pages dropped),
collapses to 5 parents, and scores Recall@1/3/5, MRR@5 and nDCG@5.

Nothing is embedded except the questions. The index, the units, the ground
truth, and earlier result files are not modified. The output files carry a
date and the script refuses to overwrite them.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\freeze_retrieval_baseline.py
    .\\.venv\\Scripts\\python.exe scripts\\freeze_retrieval_baseline.py \\
        --store data\\vectorstore\\bge-m3-candidate --books haymanote-abew --label candidate
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import date
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.retrieval.evaluation import (  # noqa: E402
    collapse_units_to_parents,
    ndcg_at_k,
    reciprocal_rank,
    score_parent_recall,
)
from app.retrieval.runtime import (  # noqa: E402
    DEFAULT_BGE_M3_VECTOR_STORE_PATH,
    create_bge_m3_service,
    default_bge_m3_model_path,
)

EVALUATION = BACKEND_ROOT / "data" / "evaluation"
PROCESSED = BACKEND_ROOT / "data" / "processed"
GROUND_TRUTH = EVALUATION / "ground-truth-v3.json"
UNIT_FILES = [
    PROCESSED / "10commandments.retrieval-units.json",
    PROCESSED / "meron.retrieval-units.json",
    PROCESSED / "halewotegziabher.retrieval-units.json",
]
FROZEN_182 = EVALUATION / "retrieval-evaluation-bge-m3.json"
SEARCH_TOP_K = 20
PARENT_WIDTH = 5


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--store", type=Path, default=DEFAULT_BGE_M3_VECTOR_STORE_PATH)
    parser.add_argument("--books", nargs="*", default=[])
    parser.add_argument("--label", default="197-units")
    args = parser.parse_args()
    store_path = args.store if args.store.is_absolute() else BACKEND_ROOT / args.store
    unit_files = UNIT_FILES + [
        PROCESSED / "books" / book / "retrieval-units.json" for book in args.books
    ]
    stamp = date.today().isoformat()
    out_json = EVALUATION / f"retrieval-baseline-{args.label}-{stamp}.json"
    out_md = EVALUATION / f"retrieval-baseline-{args.label}-{stamp}-report.md"
    for path in (out_json, out_md):
        if path.exists():
            print(f"Refusing to overwrite {path.name}.")
            return 1

    model_path = default_bge_m3_model_path()
    if model_path is None:
        print("The pinned local BGE-M3 copy is missing; refusing to download.")
        return 1

    expected_ids: set[str] = set()
    for path in unit_files:
        units = json.loads(path.read_text(encoding="utf-8"))["units"]
        expected_ids.update(unit["chunk_id"] for unit in units)

    started = time.perf_counter()
    service = create_bge_m3_service(persist_path=store_path, model_path=model_path)
    load_seconds = time.perf_counter() - started
    stored_ids = service.vector_store.stored_ids()
    if stored_ids != expected_ids:
        print(
            f"Index does not match the unit files: {len(stored_ids)} stored, "
            f"{len(expected_ids)} expected."
        )
        return 1

    ground_truth = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    questions = ground_truth["questions"]
    rows: list[dict] = []
    parents_by_question: dict[str, list[str]] = {}
    for question in questions:
        query = str(question["question"]).strip()
        t0 = time.perf_counter()
        hits = service.search(query, top_k=SEARCH_TOP_K)
        seconds = time.perf_counter() - t0
        parents = collapse_units_to_parents([hit.chunk_id for hit in hits], PARENT_WIDTH)
        qid = str(question["question_id"])
        parents_by_question[qid] = parents
        relevant = [str(chunk) for chunk in question["relevant_chunk_ids"]]
        rows.append(
            {
                "question_id": qid,
                "question": question["question"],
                "question_type": question.get("question_type"),
                "metric_eligible": bool(question["metric_eligible"]),
                "search_seconds": round(seconds, 4),
                "unit_ranking": [
                    {
                        "rank": rank,
                        "unit_id": hit.chunk_id,
                        "document_id": hit.document_id,
                        "page_start": hit.page_start,
                        "page_end": hit.page_end,
                        "similarity_score": round(hit.similarity_score, 6),
                    }
                    for rank, hit in enumerate(hits, start=1)
                ],
                "parent_ranking": parents,
                "reciprocal_rank_at_5": reciprocal_rank(parents, relevant, PARENT_WIDTH),
                "ndcg_at_5": round(ndcg_at_k(parents, relevant, PARENT_WIDTH), 6),
            }
        )

    scored = score_parent_recall(questions, parents_by_question)
    by_id = {row["question_id"]: row for row in scored["questions"]}
    for row in rows:
        row["first_relevant_parent_rank"] = by_id[row["question_id"]][
            "first_relevant_parent_rank"
        ]
    eligible = [row for row in rows if row["metric_eligible"]]
    n = len(eligible)
    mrr = sum(row["reciprocal_rank_at_5"] for row in eligible) / n
    ndcg = sum(row["ndcg_at_5"] for row in eligible) / n

    by_type: dict[str, dict[str, float]] = {}
    for kind in sorted({str(row["question_type"]) for row in eligible}):
        group = [row for row in eligible if str(row["question_type"]) == kind]
        by_type[kind] = {
            "questions": len(group),
            "recall_at_1": sum(1 for r in group if r["first_relevant_parent_rank"] == 1),
            "mrr_at_5": round(sum(r["reciprocal_rank_at_5"] for r in group) / len(group), 4),
            "ndcg_at_5": round(sum(r["ndcg_at_5"] for r in group) / len(group), 4),
        }

    frozen = json.loads(FROZEN_182.read_text(encoding="utf-8"))
    frozen_ranks = {
        row["question_id"]: row["first_relevant_parent_rank"] for row in frozen["questions"]
    }
    changes = [
        {
            "question_id": row["question_id"],
            "rank_182_units": frozen_ranks.get(row["question_id"]),
            "rank_197_units": row["first_relevant_parent_rank"],
        }
        for row in eligible
        if frozen_ranks.get(row["question_id"]) != row["first_relevant_parent_rank"]
    ]
    foreign = sorted(
        {
            hit["unit_id"]
            for row in eligible
            for hit in row["unit_ranking"]
            if hit["document_id"] != "10commandments"
        }
    )

    result = {
        "status": "completed",
        "date": stamp,
        "benchmark": "ground-truth-v3",
        "search_path": "RetrievalService.search (production): dense BGE-M3, URL-only pages dropped",
        "search_top_k_units": SEARCH_TOP_K,
        "parent_width": PARENT_WIDTH,
        "model_path": str(model_path),
        "vector_store": str(store_path.relative_to(BACKEND_ROOT)),
        "books": ["10commandments", "meron", "halewotegziabher", *args.books],
        "index_unit_count": len(stored_ids),
        "hashes": {
            "ground_truth": sha256(GROUND_TRUTH),
            **{str(path.relative_to(PROCESSED)): sha256(path) for path in unit_files},
        },
        "model_load_seconds": round(load_seconds, 1),
        "eligible": n,
        "excluded_question_ids": [row["question_id"] for row in rows if not row["metric_eligible"]],
        "recall_at_1": scored["hits"][1],
        "recall_at_3": scored["hits"][3],
        "recall_at_5": scored["hits"][5],
        "mrr_at_5": round(mrr, 4),
        "ndcg_at_5": round(ndcg, 4),
        "by_question_type": by_type,
        "rank_changes_vs_182_unit_baseline": changes,
        "other_book_units_in_eligible_top20": foreign,
        "questions": rows,
    }
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        f"# Retrieval baseline: {args.label} ({stamp})",
        "",
        "Read-only run of the production search path on `ground-truth-v3` "
        f"({n} eligible questions; excluded: {', '.join(result['excluded_question_ids'])}). "
        "Only the questions were embedded. The index, units, and earlier results were not modified.",
        "",
        f"Index: `{result['vector_store']}`, {len(stored_ids)} units, books: {', '.join(result['books'])}.",
        "",
        f"| Metric | 182 units (frozen) | {args.label} (this run) |",
        "| --- | --- | --- |",
        f"| Recall@1 | {frozen['score']['hits']['1']}/{n} | {scored['hits'][1]}/{n} |",
        f"| Recall@3 | {frozen['score']['hits']['3']}/{n} | {scored['hits'][3]}/{n} |",
        f"| Recall@5 | {frozen['score']['hits']['5']}/{n} | {scored['hits'][5]}/{n} |",
        f"| MRR@5 | 0.917 (recomputed 2026-12-17) | {mrr:.3f} |",
        f"| nDCG@5 | not recorded | {ndcg:.3f} |",
        "",
        "## By question type",
        "",
        "| Type | Questions | Rank-1 hits | MRR@5 | nDCG@5 |",
        "| --- | --- | --- | --- | --- |",
        *[
            f"| {kind} | {v['questions']} | {v['recall_at_1']} | {v['mrr_at_5']} | {v['ndcg_at_5']} |"
            for kind, v in by_type.items()
        ],
        "",
        "## Rank changes against the 182-unit baseline",
        "",
        *(
            [
                f"- {c['question_id']}: {c['rank_182_units']} → {c['rank_197_units']}"
                for c in changes
            ]
            or ["None. Every eligible question keeps its first relevant parent rank."]
        ),
        "",
        "## Units from other books in the eligible top 20",
        "",
        *([f"- `{unit}`" for unit in foreign] or ["None."]),
        "",
        "## Limits",
        "",
        "- 14 questions from one book. This baseline cannot show quality on meron, "
        "halewotegziabher, or new books.",
        "- Several questions and the OCR text share OCR spellings (for example «አግዚአብሔር»).",
        "",
    ]
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Recall@1/3/5 {scored['hits'][1]}/{scored['hits'][3]}/{scored['hits'][5]} of {n}; "
        f"MRR@5 {mrr:.3f}; nDCG@5 {ndcg:.3f}; rank changes {len(changes)}"
    )
    print(f"Wrote {out_json.name} and {out_md.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
