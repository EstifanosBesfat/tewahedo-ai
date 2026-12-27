"""Two searches are compared by the passages they would send, without asking Gemini."""

from __future__ import annotations

from app.evaluation.gold import GoldQuestion
from scripts.compare_prepared import compare


def _question(number: int, *chunks: str) -> GoldQuestion:
    return GoldQuestion.model_validate(
        {
            "question_id": f"q{number}", "question": "ሜሮን ምንድን ነው?", "language": "am",
            "category": "direct", "answerable": True, "expected_behavior": "answer",
            "evidence": [
                {"document_id": "meron", "chunk_ids": list(chunks), "pdf_pages": [1], "quotes": ["ሜሮን"]}
            ],
            "metric_eligible": False,
            "review": {"status": "draft_unverified"},
            "origin": {"set": "test", "id": str(number)},
        }
    )


def _request(best: list[str], more: list[str] = (), section: list[str] = ()) -> dict:
    def passages(ids):
        return [{"parent_chunk_id": item} for item in ids]

    return {"passages": passages(best), "more_passages": passages(more), "section": passages(section)}


def test_a_passage_counts_wherever_it_is_sent() -> None:
    questions = [_question(1, "a", "b"), _question(2, "c")]
    old = {"q1": _request(["x", "a"]), "q2": _request(["c"])}
    new = {"q1": _request(["a"], section=["b"]), "q2": _request(["x"], more=["c"])}
    lines = compare(questions, old, new)
    assert lines[0] == "2 questions, 0 left out"
    assert "first 1, in the best five 2, everything needed is sent 1" in lines[1]
    assert "first 1, in the best five 1, everything needed is sent 2" in lines[2]
    assert lines[3:] == ["  q1: sent 0.50 -> 1.00"]


def test_questions_about_unfinished_passages_are_left_out() -> None:
    questions = [_question(1, "a"), _question(2, "b")]
    saved = {"q1": _request(["a"]), "q2": _request([])}
    assert compare(questions, saved, saved, skip={"b"})[0] == "1 questions, 1 left out"
