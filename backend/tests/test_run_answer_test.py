from app.evaluation.gold import GoldSet
from scripts.run_answer_test import (
    QUESTIONS,
    automatic_checks,
    load_questions,
    runnable,
    saved_answer,
    waiting_tries,
)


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


def test_every_question_gets_one_try_before_any_gets_a_second() -> None:
    questions = GoldSet.model_validate_json(QUESTIONS.read_text(encoding="utf-8")).questions[:2]
    first, second = (q.question_id for q in questions)
    assert [key for key, _ in waiting_tries(questions, {}, tries=2)] == [
        first,
        second,
        f"{first}#2",
        f"{second}#2",
    ]
    done = {first: {}, f"{second}#2": {}}
    assert [key for key, _ in waiting_tries(questions, done, tries=2)] == [second, f"{first}#2"]


def test_a_test_can_be_limited_to_some_questions() -> None:
    questions = GoldSet.model_validate_json(QUESTIONS.read_text(encoding="utf-8")).questions
    waiting = waiting_tries(questions, {}, tries=1, only=["answer-test-14", "answer-test-16"])
    assert [key for key, _ in waiting] == ["answer-test-14", "answer-test-16"]


def test_a_question_without_expected_points_still_gets_saved() -> None:
    """The lead's real questions arrive before anyone has written what a good answer holds."""

    questions = GoldSet.model_validate_json(QUESTIONS.read_text(encoding="utf-8")).questions
    unlabelled = questions[13].model_copy(update={"key_facts": [], "evidence": []})
    reply = {**_reply(False, ["other:chunk-1"]), "answer_text": "መልስ", "model_name": "m"}
    reply["corrected_claims"] = 2
    saved = saved_answer(unlabelled, reply)
    assert saved["checks"]["cited_expected_passage"] is None
    assert saved["cited"] == ["other:chunk-1"]
    assert saved["corrected_claims"] == 2


def test_a_refused_answer_shows_why_it_was_refused() -> None:
    """Without this, nobody can tell a wrong passage name from a quote that is not in the book."""

    question = GoldSet.model_validate_json(QUESTIONS.read_text(encoding="utf-8")).questions[17]
    refused = {**_reply(True, []), "answer_text": "አልተቻለም", "model_name": "m", "corrected_claims": 0}
    refused |= {
        "abstention_code": "rejected_citations",
        "rejected_citation_ids": ["meron:chunk-0099"],
        "discarded_answer_text": "ምግባረ ነፍስ",
    }
    assert saved_answer(question, refused)["refused"] == {
        "named_passages": ["meron:chunk-0099"],
        "answer_text": "ምግባረ ነፍስ",
    }
    declined = {**refused, "abstention_code": "missing_evidence"}
    assert "refused" not in saved_answer(question, declined)


def test_a_plain_list_of_real_questions_can_be_asked(tmp_path) -> None:
    """The lead writes one question on a line. Nobody has judged yet what is answerable."""

    listed = tmp_path / "real-questions.txt"
    listed.write_text("# a note\n\n ንስሐ ምንድን ነው? \nፆም ለምን?\n", encoding="utf-8-sig")
    questions = load_questions(listed)
    assert [(q.question_id, q.question) for q in questions] == [
        ("real-01", "ንስሐ ምንድን ነው?"),
        ("real-02", "ፆም ለምን?"),
    ]
    assert automatic_checks(questions[0], _reply(True, []))["declined_as_expected"] is None
    assert len(load_questions(QUESTIONS)) == 40
