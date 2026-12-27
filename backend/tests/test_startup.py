"""Startup warm-up, readiness reporting, and privacy-safe logging.

No model is loaded and no Gemini request is sent: every heavy resource is faked.
"""

from __future__ import annotations

import logging

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.answers.live as live
from app.answers.schemas import GeneratedAnswer
from app.main import app
from app.retrieval import runtime
from app.retrieval.gemini_search import DIMENSION, EMBEDDING_MODEL, GeminiSearch
from app.retrieval.live_index import IndexUnit, LiveIndex
from app.retrieval.words import WordIndex


@pytest.fixture(autouse=True)
def fresh_live_state(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    no_corrections = tmp_path / "corrections.json"
    no_corrections.write_text('{"corrections": []}', encoding="utf-8")
    monkeypatch.setattr(live, "CORRECTIONS_PATH", no_corrections)
    monkeypatch.setattr(live, "_resources", None)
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
    monkeypatch.setattr(live, "find_sections", lambda corpus: ["part"])
    monkeypatch.setattr(live, "open_search", lambda folder: _FakeSearch())

    def no_provider() -> None:
        raise AssertionError("warm-up must not need a Gemini key")

    monkeypatch.setattr(live, "gemini_provider_from_env", no_provider)
    assert live.readiness() == "idle"
    live.warm_up()
    assert live.readiness() == "ready"
    # All slow work is done now, not while the first reader waits.
    assert live._resources is not None and live._resources.sections == ["part"]


def test_warm_up_failure_is_reported_not_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(live.ParentCorpus, "load_many", lambda paths: object())

    def broken_search(folder) -> None:
        raise RuntimeError("model files missing")

    monkeypatch.setattr(live, "open_search", broken_search)
    live.warm_up()
    assert live.readiness() == "failed"


class _FakeSearch:
    min_title_similarity = 0.7

    def embed_query(self, question: str) -> list[float]:
        return [1.0]

    embed_title = embed_query

    def search_vector(self, vector: list[float], top_k: int) -> list:
        return []

    def texts(self) -> list:
        return []


def _resources() -> live.Resources:
    return live.Resources(object(), _FakeSearch(), WordIndex([]), [])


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
    monkeypatch.setattr(live, "_resources", _resources())
    monkeypatch.setattr(live, "_provider", _FakeProvider())
    monkeypatch.setattr(live, "passages_from_search_results", lambda hits, corpus, width: [])
    question = "ሜሮን ምንድን ነዉ?"
    with caplog.at_level(logging.INFO, logger="tewahedo"):
        answer = live.answer_live_question(question)
    assert answer.abstention_code == "missing_evidence"
    assert "missing_evidence" in caplog.text
    assert "corrected=0" in caplog.text
    assert question not in caplog.text


def test_passages_are_found_without_asking_for_an_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    """An answer test finds and saves its passages once, before any answer is written."""

    def no_provider() -> None:
        raise AssertionError("finding passages must not ask for an answer")

    monkeypatch.setattr(live, "gemini_provider_from_env", no_provider)
    monkeypatch.setattr(live, "_resources", _resources())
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


def test_the_folder_decides_which_search_answers(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A small index made with Gemini needs no search model on this computer."""

    unit = IndexUnit(
        chunk_id="meron:chunk-0001:unit-01", document_id="meron", page_start=1, page_end=1,
        text="ሜሮን", extraction_method="ocr", source_quality_score=90.0,
    )
    vectors = np.eye(1, DIMENSION, dtype=np.float32)
    LiveIndex(EMBEDDING_MODEL, [unit], vectors, {}).save(tmp_path / "small")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(live, "load_backend_env", lambda: None)
    assert isinstance(live.open_search(tmp_path / "small"), GeminiSearch)

    monkeypatch.setenv("TEWAHEDO_VECTOR_STORE", str(tmp_path / "small"))
    live.live_document_ids.cache_clear()
    try:
        assert live.live_document_ids() == {"meron"}
    finally:
        live.live_document_ids.cache_clear()

    monkeypatch.setattr(runtime, "create_bge_m3_service", lambda persist_path: persist_path)
    assert live.open_search(tmp_path / "chroma") == tmp_path / "chroma"
