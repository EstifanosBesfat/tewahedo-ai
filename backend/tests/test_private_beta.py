"""The app on the internet: only invited people, daily limits, cited pages only."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.answers.gemini import GeminiAnswerError
from app.answers.schemas import GeneratedAnswer
from app.beta import BetaStore
from tests.test_answer_route import _answer

QUESTION = {"question": "ሜሮን ምንድን ነዉ?"}


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> BetaStore:
    store = BetaStore(tmp_path / "beta.db")
    monkeypatch.setattr(main, "BETA", store)
    monkeypatch.setattr(main, "answer_live_question", lambda question: _answer())
    return store


@pytest.fixture()
def client(store: BetaStore, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("TEWAHEDO_REQUIRE_INVITE", "1")
    return TestClient(main.app, base_url="https://testserver")


def _sign_in(client: TestClient, store: BetaStore, name: str = "tester-01") -> None:
    assert client.post("/session", json={"code": store.invite(name)}).status_code == 200


def test_nothing_but_health_and_sign_in_is_open_to_strangers(client: TestClient) -> None:
    open_paths = {"/health", "/session"}
    closed = {route.path for route in main.app.routes} - open_paths
    assert {"/answers", "/documents", "/feedback", "/openapi.json"} <= closed
    for path in closed:
        url = re.sub(r"\{[^}]+\}", "1", path)
        for method in ("GET", "POST"):
            assert client.request(method, url, json=QUESTION).status_code == 401, (method, path)
    assert client.get("/no-such-page").status_code == 401
    assert client.get("/health").status_code == 200


def test_an_invited_person_can_ask(client: TestClient, store: BetaStore) -> None:
    assert client.get("/session").json() == {"signed_in": False}
    _sign_in(client, store)
    assert client.get("/session").json() == {"signed_in": True}
    assert client.post("/answers", json=QUESTION).status_code == 200


def test_a_wrong_code_is_refused(client: TestClient) -> None:
    response = client.post("/session", json={"code": "AAAAA-AAAAA"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "wrong_code"
    assert "set-cookie" not in response.headers


def test_the_sign_in_cannot_be_read_by_scripts_or_sent_from_other_sites(
    client: TestClient, store: BetaStore
) -> None:
    cookie = client.post("/session", json={"code": store.invite("tester-01")}).headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie


def test_on_the_leads_own_computer_no_code_is_needed(store: BetaStore) -> None:
    client = TestClient(main.app)
    assert client.get("/session").json() == {"signed_in": True}
    assert client.post("/answers", json=QUESTION).status_code == 200


def test_a_person_reaches_their_daily_number_of_questions(
    client: TestClient, store: BetaStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEWAHEDO_QUESTIONS_PER_PERSON", "1")
    _sign_in(client, store)
    assert client.post("/answers", json=QUESTION).status_code == 200
    refused = client.post("/answers", json=QUESTION)
    assert refused.status_code == 429
    assert refused.json()["detail"]["code"] == "personal_limit"


def test_the_daily_spending_stop_refuses_before_gemini_is_asked(
    client: TestClient, store: BetaStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []
    monkeypatch.setattr(main, "answer_live_question", lambda question: asked.append(question))
    monkeypatch.setenv("TEWAHEDO_DAILY_USD", "0")
    _sign_in(client, store)
    refused = client.post("/answers", json=QUESTION)
    assert refused.status_code == 429
    assert refused.json()["detail"]["code"] == "daily_limit"
    assert asked == []


@pytest.mark.parametrize("name", ["TEWAHEDO_QUESTIONS_PER_PERSON", "TEWAHEDO_DAILY_USD"])
def test_a_misspelled_limit_stops_the_server_from_starting(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEWAHEDO_WARMUP", "0")
    monkeypatch.setenv(name, "two")
    with pytest.raises(ValueError), TestClient(main.app):
        pass


def test_feedback_belongs_to_an_answer(client: TestClient, store: BetaStore) -> None:
    _sign_in(client, store)
    answer_id = client.post("/answers", json=QUESTION).json()["answer_id"]
    assert client.post("/feedback", json={"answer_id": answer_id, "verdict": "wrong"}).status_code == 204
    assert store.report()[0].wrong == ["meron:1"]
    assert client.post("/feedback", json={"answer_id": "made-up", "verdict": "wrong"}).status_code == 404
    assert client.post("/feedback", json={"answer_id": answer_id, "verdict": "bad"}).status_code == 422


def test_no_question_reaches_the_log_or_the_file(
    client: TestClient, store: BetaStore, tmp_path: Path, caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(question: str) -> GeneratedAnswer:
        raise GeminiAnswerError("server_error", "Gemini is down.")

    _sign_in(client, store)
    with caplog.at_level(logging.DEBUG):
        client.post("/answers", json=QUESTION)
        monkeypatch.setattr(main, "answer_live_question", fail)
        assert client.post("/answers", json=QUESTION).status_code == 502
    assert "answer failed code=server_error" in caplog.text
    assert "ሜሮን" not in caplog.text
    assert "ሜሮን".encode() not in (tmp_path / "beta.db").read_bytes()


def test_whole_books_and_uploads_are_not_offered() -> None:
    client = TestClient(main.app)
    assert client.get("/documents/meron/file").status_code == 404
    assert client.post("/ingest", json={"filename": "meron.pdf"}).status_code == 404


def test_only_pages_an_answer_showed_can_be_opened(
    client: TestClient, store: BetaStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pymupdf.open() as document:
        document.new_page()
        document.new_page()
        document.save(tmp_path / "meron.pdf")
    monkeypatch.setattr(main, "_verified_pdf", lambda document_id: tmp_path / "meron.pdf")
    _sign_in(client, store)
    citation = client.post("/answers", json=QUESTION).json()["citations"][0]
    assert "pdf_url" not in citation
    url = citation["page_views"][0]["image_url"]
    assert url.startswith("/documents/meron/pages/1/image?key=")
    assert client.get(url).status_code == 200
    assert client.get(url.replace("/pages/1/", "/pages/2/")).status_code == 403
    assert client.get("/documents/meron/pages/1/image").status_code == 403


def test_the_book_list_holds_only_books_that_can_be_searched(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "live_document_ids", lambda: {"meron"})
    assert [book["document_id"] for book in TestClient(main.app).get("/documents").json()] == ["meron"]


def test_the_online_app_refuses_to_start_where_testers_would_be_lost(monkeypatch: pytest.MonkeyPatch) -> None:
    """The free host erases its disk whenever it sleeps, and the codes would go with it."""

    monkeypatch.setenv("TEWAHEDO_REQUIRE_INVITE", "1")
    monkeypatch.setenv("TEWAHEDO_WARMUP", "0")
    monkeypatch.delenv("TEWAHEDO_STATE_DIR")
    with pytest.raises(RuntimeError, match="TEWAHEDO_DATABASE_URL"), TestClient(main.app):
        pass
    monkeypatch.setenv("TEWAHEDO_DATABASE_URL", "postgresql://example/beta")
    with TestClient(main.app):
        pass
