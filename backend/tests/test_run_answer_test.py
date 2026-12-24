from app.evaluation.gold import GoldSet
from scripts.run_answer_test import QUESTIONS, automatic_checks, runnable


def _reply(abstained: bool, cited: list[str], point: str | None = None) -> dict:
    points = [{"text": "x", "citation": {"parent_chunk_id": point} if point else None}]
    return {
        "abstained": abstained,
        "citations": [{"parent_chunk_id": c} for c in cited],
        "points": [] if abstained else points,
    }


def test_checks_and_question_file() -> None:
    questions = GoldSet.model_validate_json(QUESTIONS.read_text(encoding="utf-8")).questions
    assert len(questions) == 40
    assert all(len(q.key_facts) == len(q.evidence) for q in questions)
    assert sum(runnable(q) for q in questions) == 37

    listed, declined = questions[0], questions[-1]
    expected = listed.evidence[3].chunk_ids[0]
    assert automatic_checks(listed, _reply(False, [], expected)) == {
        "declined_as_expected": True,
        "cited_expected_passage": True,
        "unproven_points": 0,
    }
    wrong = automatic_checks(listed, _reply(False, ["other:chunk-1"]))
    assert wrong["cited_expected_passage"] is False and wrong["unproven_points"] == 1
    assert automatic_checks(listed, _reply(True, []))["declined_as_expected"] is False
    assert automatic_checks(declined, _reply(True, []))["declined_as_expected"] is True
