"""HTTP tests for live answers. The retrieval model and Gemini stay mocked."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.answers.gemini import GeminiAnswerError, GeminiConfigError
from app.answers.schemas import AnswerPoint, Citation, GeneratedAnswer
from app.main import app, image_url


def _answer() -> GeneratedAnswer:
    return GeneratedAnswer(
        question_id="ad-hoc",
        language="am",
        answer_text="ሜሮን ማለት ቅዱስ ቅብዕ ማለት ነው።",
        abstained=False,
        abstention_code="none",
        citations=[
            Citation(
                document_id="meron",
                source_filename="meron.pdf",
                parent_chunk_id="meron:chunk-0001",
                page_start=1,
                page_end=1,
                excerpt="ሜሮን ማለት ቅዱስ ቅብዕ ማለት ነው።",
                role="supports_answer",
            )
        ],
        supporting_parent_chunk_ids=["meron:chunk-0001"],
        rejected_citation_ids=[],
        provider_name="gemini",
        model_name="gemini-3.5-flash",
    )


def test_create_answer_returns_text_and_citations(monkeypatch) -> None:
    monkeypatch.setattr("app.main.answer_live_question", lambda question: _answer())
    response = TestClient(app).post("/answers", json={"question": "ሜሮን ምንድን ነዉ?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer_text"] == "ሜሮን ማለት ቅዱስ ቅብዕ ማለት ነው።"
    assert body["abstained"] is False
    assert body["abstention_code"] == "none"
    assert body["model_name"] == "gemini-3.5-flash"
    assert body["citations"] == [
        {
            "document_id": "meron",
            "document_title": "ምስጢረ ሜሮን",
            "source_filename": "meron.pdf",
            "parent_chunk_id": "meron:chunk-0001",
            "page_start": 1,
            "page_end": 1,
            "printed_page_label": None,
            "role": "supports_answer",
            "excerpt": "ሜሮን ማለት ቅዱስ ቅብዕ ማለት ነው።",
            "relevance": None,
            "quotes": [],
            "page_views": [
                {"page": 1, "image_url": image_url("meron", 1), "boxes": []}
            ],
        }
    ]


def test_each_point_carries_its_own_source(monkeypatch) -> None:
    answer = _answer()
    points = [
        AnswerPoint(text="አንድ", citation=answer.citations[0]),
        AnswerPoint(text="ሁለት", citation=None),
    ]
    listed = answer.model_copy(update={"points": points})
    monkeypatch.setattr("app.main.answer_live_question", lambda question: listed)
    body = TestClient(app).post("/answers", json={"question": "ምን ምን ናቸው?"}).json()
    assert [point["text"] for point in body["points"]] == ["አንድ", "ሁለት"]
    assert body["points"][0]["citation"]["page_views"][0]["page"] == 1
    assert body["points"][1]["citation"] is None


def test_create_answer_rejects_a_blank_question() -> None:
    response = TestClient(app).post("/answers", json={"question": "   "})
    assert response.status_code == 422


def test_create_answer_maps_rate_limit(monkeypatch) -> None:
    def raise_rate_limit(question: str) -> GeneratedAnswer:
        raise GeminiAnswerError("rate_limit", "Gemini is rate limited. Try again soon.")

    monkeypatch.setattr("app.main.answer_live_question", raise_rate_limit)
    response = TestClient(app).post("/answers", json={"question": "ሜሮን ምንድን ነዉ?"})
    assert response.status_code == 429
    assert response.json()["detail"] == {
        "code": "rate_limit",
        "message": "Gemini is rate limited. Try again soon.",
    }


def test_create_answer_maps_missing_config(monkeypatch) -> None:
    def raise_config(question: str) -> GeneratedAnswer:
        raise GeminiConfigError("missing_api_key", "Set GEMINI_API_KEY in backend/.env.")

    monkeypatch.setattr("app.main.answer_live_question", raise_config)
    response = TestClient(app).post("/answers", json={"question": "ሜሮን ምንድን ነዉ?"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "missing_api_key"


def test_a_used_up_day_reaches_the_reader_as_a_limit(monkeypatch) -> None:
    def used_up(question: str) -> GeneratedAnswer:
        raise GeminiAnswerError("daily_limit", "Today's Gemini requests are used up.")

    monkeypatch.setattr("app.main.answer_live_question", used_up)
    response = TestClient(app).post("/answers", json={"question": "ሜሮን ምንድን ነዉ?"})
    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "daily_limit"
