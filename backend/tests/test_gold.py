"""Gold evaluation v4: one schema, honest review status, checkable quotes."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.evaluation.gold import GoldQuestion, GoldSet, quote_found, verify_quotes


def question(**overrides) -> dict:
    base = {
        "question_id": "q-01",
        "question": "ሜሮን ምንድን ነው?",
        "category": "direct",
        "answerable": True,
        "expected_behavior": "answer",
        "expected_answer": "ሜሮን ቅዱስ ቅብዕ ነው።",
        "key_facts": ["ቅዱስ ቅብዕ"],
        "evidence": [
            {
                "document_id": "meron",
                "chunk_ids": ["meron:chunk-0001"],
                "pdf_pages": [1],
                "quotes": ["ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"],
            }
        ],
        "metric_eligible": True,
        "review": {"status": "verified", "reviewed_by": "project lead", "reviewed_on": "2026-12-18"},
        "origin": {"set": "test", "id": "q-01"},
    }
    base.update(overrides)
    return base


def test_quote_matching_ignores_spaces_and_follows_ellipses_in_order() -> None:
    text = "ይህ ትአዛዝ አሥርቱ ትእዛዛት ከመጻፋቸው በፊት እግዚአብሔር ራሱ አብነት በመሆን የሰጠው ቀዳማዊ ትእዛዝ ነው"
    assert quote_found("ይህ ትአዛዝ አሥርቱ ትእዛዛት ከመጻፋቸው በፊት … የሰጠው ቀዳማዊ ትእዛዝ ነው", text)
    assert quote_found("ይህ ትአዛዝ  አሥርቱ\nትእዛዛት", text)
    assert not quote_found("የሰጠው ቀዳማዊ … ይህ ትአዛዝ", text)
    assert not quote_found("ፈጽሞ የሌለ ቃል", text)
    assert not quote_found("", text)


def test_valid_question_loads() -> None:
    assert GoldQuestion.model_validate(question()).review.status == "verified"


@pytest.mark.parametrize(
    "bad",
    [
        {"review": {"status": "verified", "reviewed_by": None}},
        {"answerable": False},
        {"category": "out_of_scope", "answerable": False, "expected_behavior": "answer", "metric_eligible": False, "evidence": []},
        {"evidence": [], "metric_eligible": True},
        {"category": "made_up"},
    ],
)
def test_inconsistent_questions_are_rejected(bad: dict) -> None:
    with pytest.raises(ValidationError):
        GoldQuestion.model_validate(question(**bad))


def test_out_of_scope_question_abstains_without_evidence() -> None:
    item = GoldQuestion.model_validate(
        question(
            category="out_of_scope",
            answerable=False,
            expected_behavior="abstain",
            evidence=[],
            metric_eligible=False,
            key_facts=[],
        )
    )
    assert item.expected_behavior == "abstain"


def test_duplicate_ids_are_rejected() -> None:
    with pytest.raises(ValidationError):
        GoldSet.model_validate({"version": "gold-v4", "questions": [question(), question()]})


def test_verify_quotes_reports_quotes_missing_from_cited_chunks() -> None:
    gold = GoldSet.model_validate(
        {
            "version": "gold-v4",
            "questions": [
                question(),
                question(
                    question_id="q-02",
                    evidence=[
                        {
                            "document_id": "meron",
                            "chunk_ids": ["meron:chunk-0001"],
                            "pdf_pages": [1],
                            "quotes": ["የሌለ ጥቅስ"],
                        }
                    ],
                ),
            ],
        }
    )
    chunks = {"meron:chunk-0001": "ምስጢረ ሜሮን ሜሮን ማለት ቅዱስ ቅብዕ ነዉ። «ሜሮን» ቃሉ ግሪክ"}
    assert verify_quotes(gold, chunks) == {"q-02": ["የሌለ ጥቅስ"]}


def test_a_quote_may_span_the_evidence_chunks_in_order() -> None:
    gold = GoldSet.model_validate(
        {
            "version": "gold-v4",
            "questions": [
                question(
                    evidence=[
                        {
                            "document_id": "meron",
                            "chunk_ids": ["meron:chunk-0001", "meron:chunk-0002"],
                            "pdf_pages": [1],
                            "quotes": ["ቅዱስ ቅብዕ … ቃሉ ግሪክ"],
                        }
                    ]
                )
            ],
        }
    )
    chunks = {"meron:chunk-0001": "ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።", "meron:chunk-0002": "«ሜሮን» ቃሉ ግሪክ ሲሆን"}
    assert verify_quotes(gold, chunks) == {}


def test_closest_passage_finds_a_spelling_variant_and_returns_readable_text() -> None:
    from app.evaluation.gold import closest_passage

    text = "ምስጢረ ሜሮን ጥያቄ- ሜሮን ምንድን ነዉ: ሜሮን ማለት ቅዱስ ቅብዕ ነዉ። «ሜሮን» ቃሉ ግሪክ ሲሆን"
    ratio, snippet = closest_passage("ሜሮን ማለት ቅዱስ ቅብዕ ነው።", text)
    assert ratio > 0.9
    assert snippet == "ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"
    low, _ = closest_passage("ፍጹም ሌላ ርዕስ የሚናገር ዓረፍተ ነገር", text)
    assert low < 0.6
