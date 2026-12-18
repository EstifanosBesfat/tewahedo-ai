"""Startup warm-up, readiness reporting, and privacy-safe logging.

No model is loaded and no Gemini request is sent: every heavy resource is faked.
"""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

import app.answers.live as live
from app.answers.schemas import GeneratedAnswer
from app.main import app


@pytest.fixture(autouse=True)
def fresh_live_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(live, "_corpus", None)
    monkeypatch.setattr(live, "_service", None)
    monkeypatch.setattr(live, "_provider", None)
    monkeypatch.setattr(live, "_state", "idle")


def test_health_reports_resource_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.main.readiness", lambda: "loading")
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "resources": "loading"}


def test_startup_starts_warm_up(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.delenv("TEWAHEDO_WARMUP", raising=False)
    monkeypatch.setattr("app.main.start_warm_up", lambda: calls.append("started"))
    with TestClient(app):
        pass
    assert calls == ["started"]


def test_startup_skips_warm_up_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setenv("TEWAHEDO_WARMUP", "0")
    monkeypatch.setattr("app.main.start_warm_up", lambda: calls.append("started"))
    with TestClient(app):
        pass
    assert calls == []


def test_warm_up_marks_ready_without_building_the_llm_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(live.ParentCorpus, "load_many", lambda paths: object())
    monkeypatch.setattr(live, "create_bge_m3_service", lambda: object())

    def no_provider() -> None:
        raise AssertionError("warm-up must not need a Gemini key")

    monkeypatch.setattr(live, "gemini_provider_from_env", no_provider)
    assert live.readiness() == "idle"
    live.warm_up()
    assert live.readiness() == "ready"


def test_warm_up_failure_is_reported_not_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(live.ParentCorpus, "load_many", lambda paths: object())

    def broken_service() -> None:
        raise RuntimeError("model files missing")

    monkeypatch.setattr(live, "create_bge_m3_service", broken_service)
    live.warm_up()
    assert live.readiness() == "failed"


class _FakeService:
    def search(self, question: str, top_k: int) -> list:
        return []


class _FakeProvider:
    def generate(self, request) -> GeneratedAnswer:
        return GeneratedAnswer(
            question_id=request.question_id,
            language="am",
            answer_text="ከተገኙ ምንጮች ይህን ጥያቄ ማረጋገጥ አልተቻለም።",
            abstained=True,
            abstention_code="missing_evidence",
            citations=[],
            supporting_parent_chunk_ids=[],
            rejected_citation_ids=[],
            provider_name="fake",
            model_name="fake-model",
        )


def test_answer_logs_outcome_but_never_the_question(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(live, "_corpus", object())
    monkeypatch.setattr(live, "_service", _FakeService())
    monkeypatch.setattr(live, "_provider", _FakeProvider())
    monkeypatch.setattr(live, "passages_from_search_results", lambda hits, corpus: [])
    question = "ሜሮን ምንድን ነዉ?"
    with caplog.at_level(logging.INFO, logger="tewahedo"):
        answer = live.answer_live_question(question)
    assert answer.abstention_code == "missing_evidence"
    assert "missing_evidence" in caplog.text
    assert question not in caplog.text
