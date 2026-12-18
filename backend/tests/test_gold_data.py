"""The committed gold-v4 set loads, and verified quotes do not silently drift."""

from __future__ import annotations

import json
from pathlib import Path

from app.evaluation.gold import GoldSet, verify_quotes

DATA = Path(__file__).resolve().parents[1] / "data"
GOLD = GoldSet.model_validate_json((DATA / "evaluation" / "gold-v4.json").read_text(encoding="utf-8"))

# Quotes the reviewer lightly corrected from OCR text (stray «.», «ገንዝብን» → «ገንዘብን»).
# Listed in data/evaluation/gold-v4-quote-issues.md for review; this set may shrink, never grow.
KNOWN_VERIFIED_QUOTE_ISSUES = {"direct-04", "paraphrased-03", "paraphrased-04", "paraphrased-05"}


def test_gold_v4_counts_and_review_status() -> None:
    statuses = [question.review.status for question in GOLD.questions]
    assert statuses.count("verified") == 15
    verified_eligible = [
        q for q in GOLD.questions if q.review.status == "verified" and q.metric_eligible
    ]
    assert len(verified_eligible) == 14


def test_no_new_verified_quote_problems() -> None:
    texts: dict[str, str] = {}
    for path in (DATA / "processed").glob("*.chunks.json"):
        for chunk in json.loads(path.read_text(encoding="utf-8"))["chunks"]:
            texts[chunk["chunk_id"]] = chunk["text"]
    verified = {q.question_id for q in GOLD.questions if q.review.status == "verified"}
    problems = set(verify_quotes(GOLD, texts)) & verified
    assert problems <= KNOWN_VERIFIED_QUOTE_ISSUES


def test_metric_chunks_of_verified_questions_exist() -> None:
    known: set[str] = set()
    for path in (DATA / "processed").glob("*.chunks.json"):
        known |= {chunk["chunk_id"] for chunk in json.loads(path.read_text(encoding="utf-8"))["chunks"]}
    for question in GOLD.questions:
        if question.review.status == "verified":
            for evidence in question.evidence:
                assert set(evidence.chunk_ids) <= known, question.question_id
