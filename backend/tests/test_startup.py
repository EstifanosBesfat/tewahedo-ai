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
def fresh_live_state(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    no_corrections = tmp_path / "corrections.json"
    no_corrections.write_text('{"corrections": []}', encoding="utf-8")
    monkeypatch.setattr(live, "CORRECTIONS_PATH", no_corrections)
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
    monkeypatch.setattr(live, "create_bge_m3_service", lambda **kwargs: object())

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

    def broken_service(**kwargs) -> None:
        raise RuntimeError("model files missing")

    monkeypatch.setattr(live, "create_bge_m3_service", broken_service)
    live.warm_up()
    assert live.readiness() == "failed"


class _FakeStore:
    def texts(self) -> list:
        return []


class _FakeService:
    vector_store = _FakeStore()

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
    monkeypatch.setattr(live, "_words", None)
    monkeypatch.setattr(live, "passages_from_search_results", lambda hits, corpus, width: [])
    question = "ሜሮን ምንድን ነዉ?"
    with caplog.at_level(logging.INFO, logger="tewahedo"):
        answer = live.answer_live_question(question)
    assert answer.abstention_code == "missing_evidence"
    assert "missing_evidence" in caplog.text
    assert "corrected=0" in caplog.text
    assert question not in caplog.text


def test_passages_are_found_without_a_gemini_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """An answer test saves its passages once, then closes the search model."""

    def no_provider() -> None:
        raise AssertionError("finding passages must not need a Gemini key")

    monkeypatch.setattr(live, "gemini_provider_from_env", no_provider)
    monkeypatch.setattr(live, "_corpus", object())
    monkeypatch.setattr(live, "_service", _FakeService())
    monkeypatch.setattr(live, "_words", None)
    monkeypatch.setattr(live, "passages_from_search_results", lambda hits, corpus, width: [])
    request = live.build_request("  ሜሮን ምንድን ነዉ? ")
    assert request.question == "ሜሮን ምንድን ነዉ?"
    assert request.passages == [] and request.section == []


def test_corpus_paths_come_from_the_registry(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    from app.sources.registry import SourceRegistry

    processed = tmp_path / "processed"
    (processed / "books" / "big").mkdir(parents=True)
    (processed / "small.chunks.json").write_text("{}", encoding="utf-8")
    (processed / "books" / "big" / "chunks.json").write_text("{}", encoding="utf-8")
    record = {
        "title": "t",
        "title_status": "working",
        "sha256": "0" * 64,
        "page_count": 1,
        "authority_category": "book",
        "source": {},
    }
    registry_path = tmp_path / "documents.json"
    registry_path.write_text(
        json.dumps(
            {
                "documents": [
                    {**record, "document_id": "small", "source_filename": "small.pdf"},
                    {**record, "document_id": "big", "source_filename": "big.pdf"},
                    {**record, "document_id": "unbuilt", "source_filename": "unbuilt.pdf"},
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(live, "PROCESSED", processed)
    paths = live.corpus_paths(SourceRegistry.load(registry_path))
    assert paths == [processed / "small.chunks.json", processed / "books" / "big" / "chunks.json"]


def test_index_path_defaults_to_live_and_can_be_overridden(monkeypatch: pytest.MonkeyPatch) -> None:

    monkeypatch.delenv("TEWAHEDO_VECTOR_STORE", raising=False)
    assert live.vector_store_path() == live.BACKEND_ROOT / "data" / "vectorstore" / "bge-m3-6-books"
    monkeypatch.setenv("TEWAHEDO_VECTOR_STORE", "data/vectorstore/bge-m3-candidate")
    assert live.vector_store_path() == live.BACKEND_ROOT / "data" / "vectorstore" / "bge-m3-candidate"
