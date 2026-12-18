"""Merge the existing question sets into data/evaluation/gold-v4.json.

Sources are read, never changed:

- ground-truth-v3.json: human-approved; becomes ``verified``. Its metric
  chunks stay exactly the approved ``relevant_chunk_ids``.
- manual-review-questions-20.json: its own status is awaiting human review;
  becomes ``draft_unverified``.
- haymanote-abew-draft-questions.json: Claude's drafts; ``draft_unverified``.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\build_gold_v4.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.evaluation.gold import GoldSet, closest_passage, quote_found  # noqa: E402

FUZZY_LOCATE = 0.85

EVALUATION = BACKEND_ROOT / "data" / "evaluation"
PROCESSED = BACKEND_ROOT / "data" / "processed"


def chunk_texts(document_id: str) -> dict[str, str]:
    path = PROCESSED / f"{document_id}.chunks.json"
    if not path.is_file():
        return {}
    chunks = json.loads(path.read_text(encoding="utf-8"))["chunks"]
    return {chunk["chunk_id"]: chunk["text"] for chunk in chunks}


def locate_chunks(document_id: str, quotes: list[str]) -> tuple[list[str], str | None]:
    """Chunks holding each quote: exact first, else the closest above 0.85.

    Returns the ids and how they were found ("exact", "close", or None).
    """

    texts = chunk_texts(document_id)
    found: list[str] = []
    method = "exact"
    for quote in quotes:
        exact = [cid for cid, text in texts.items() if quote_found(quote, text)]
        if exact:
            found += [cid for cid in exact if cid not in found]
            continue
        fragments = [part for part in quote.split("…") if part.strip()]
        for fragment in fragments:
            scored = [(closest_passage(fragment, text)[0], cid) for cid, text in texts.items()]
            ratio, cid = max(scored, default=(0.0, None))
            if cid is not None and ratio >= FUZZY_LOCATE:
                method = "close"
                if cid not in found:
                    found.append(cid)
    return found, (method if found else None)


def as_list(value) -> list[str]:
    if value is None:
        return []
    return [value] if isinstance(value, str) else [str(item) for item in value]


def from_v3(data: dict) -> list[dict]:
    review = {
        "status": "verified",
        "reviewed_by": "human review recorded in ground-truth-v3",
        "note": data.get("correction"),
    }
    items = []
    for q in data["questions"]:
        pages_by_chunk = {
            ref["chunk_id"]: ref.get("pages", []) for ref in q.get("source_references") or []
        }
        if q["metric_eligible"]:
            relevant = q["relevant_chunk_ids"]
            evidence = [
                {
                    "document_id": "10commandments",
                    "chunk_ids": relevant,
                    "pdf_pages": sorted({p for c in relevant for p in pages_by_chunk.get(c, [])}),
                    "quotes": as_list(q.get("decisive_amharic")),
                }
            ]
            behavior = "answer"
        else:
            evidence = [
                {
                    "document_id": "10commandments",
                    "chunk_ids": sense.get("chunk_ids") or [sense["chunk_id"]],
                    "pdf_pages": sense.get("pages", []),
                    "quotes": as_list(sense.get("decisive_amharic")),
                }
                for sense in q.get("documented_senses") or []
            ]
            behavior = "show_both"
        items.append(
            {
                "question_id": q["question_id"],
                "question": q["question"],
                "category": q["question_type"],
                "answerable": True,
                "expected_behavior": behavior,
                "expected_answer": None,
                "key_facts": [],
                "evidence": evidence,
                "metric_eligible": q["metric_eligible"],
                "exclusion_reason": q.get("exclusion_reason"),
                "review": review,
                "origin": {"set": "ground-truth-v3", "id": q["question_id"]},
            }
        )
    return items


def from_set20(data: dict) -> list[dict]:
    items = []
    for q in data["questions"]:
        chunk_ids = q.get("chunk_ids") or []
        answerable = bool(q["answerable"])
        located = None
        if not chunk_ids and q.get("document_id") and q.get("decisive_amharic"):
            chunk_ids, located = locate_chunks(q["document_id"], as_list(q["decisive_amharic"]))
        evidence = []
        if q.get("document_id"):
            evidence.append(
                {
                    "document_id": q["document_id"],
                    "chunk_ids": chunk_ids,
                    "pdf_pages": q.get("pages") or [],
                    "quotes": as_list(q.get("decisive_amharic")),
                }
            )
        items.append(
            {
                "question_id": q["question_id"],
                "question": q["question"],
                "category": q["category"],
                "answerable": answerable,
                "expected_behavior": "answer" if answerable else "abstain",
                "expected_answer": q.get("expected_answer"),
                "key_facts": [],
                "evidence": evidence,
                "metric_eligible": answerable and bool(chunk_ids),
                "review": {
                    "status": "draft_unverified",
                    "note": (
                        f"Source set status: {data.get('status')}. "
                        + (
                            f"Chunk ids located automatically from the decisive quote ({located} match). "
                            if located
                            else ""
                        )
                        + f"Reviewer check: {q.get('reviewer_check')}"
                    ),
                },
                "origin": {"set": "manual-review-questions-20", "id": q["question_id"]},
            }
        )
    return items


def from_drafts(data: dict) -> list[dict]:
    return [
        {
            "question_id": q["question_id"],
            "question": q["question"],
            "category": q["category"],
            "answerable": True,
            "expected_behavior": "answer",
            "key_facts": q.get("expected_key_facts", []),
            "evidence": [
                {
                    "document_id": "haymanote-abew",
                    "chunk_ids": q["relevant_chunk_ids"],
                    "pdf_pages": q.get("pdf_pages", []),
                    "quotes": [],
                }
            ],
            "metric_eligible": True,
            "review": {"status": "draft_unverified", "note": data.get("created_by")},
            "origin": {"set": "haymanote-abew-draft-questions", "id": q["question_id"]},
        }
        for q in data["questions"]
    ]


def main() -> int:
    def load(name: str) -> dict:
        return json.loads((EVALUATION / name).read_text(encoding="utf-8"))

    questions = (
        from_v3(load("ground-truth-v3.json"))
        + from_set20(load("manual-review-questions-20.json"))
        + from_drafts(load("haymanote-abew-draft-questions.json"))
    )
    gold = GoldSet.model_validate(
        {
            "version": "gold-v4",
            "notes": (
                "Built by scripts/build_gold_v4.py from ground-truth-v3 (verified), "
                "manual-review-questions-20 and haymanote-abew-draft-questions (both "
                "draft_unverified). Only verified questions are ground truth."
            ),
            "questions": questions,
        }
    )
    out = EVALUATION / "gold-v4.json"
    out.write_text(gold.model_dump_json(indent=1, exclude_none=True) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for q in gold.questions:
        counts[q.review.status] = counts.get(q.review.status, 0) + 1
    print(json.dumps({"questions": len(gold.questions), "by_review_status": counts}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
