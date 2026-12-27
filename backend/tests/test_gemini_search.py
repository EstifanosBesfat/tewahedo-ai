"""The live search: Gemini turns text into numbers, and one small file holds the books'."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from app.answers.gemini import GeminiAnswerError, GeminiTransportError
from app.retrieval.gemini_search import (
    DIMENSION,
    EMBEDDING_MODEL,
    GeminiEmbedder,
    GeminiSearch,
    passage_input,
    query_input,
)
from app.retrieval.live_index import IndexUnit, LiveIndex

KEY = "secret-key"


def _unit(number: int, text: str = "ሜሮን ቅዱስ ቅብዕ ነው።", book: str = "meron") -> IndexUnit:
    return IndexUnit(
        chunk_id=f"{book}:chunk-{number:04d}:unit-01",
        document_id=book,
        page_start=number,
        page_end=number,
        text=text,
        extraction_method="ocr",
        source_quality_score=90.0,
    )


def _toward(*parts: float) -> list[float]:
    return [*parts, *[0.0] * (DIMENSION - len(parts))]


@pytest.fixture()
def index() -> LiveIndex:
    units = [_unit(1), _unit(2), _unit(3, book="tselot-slides")]
    vectors = np.array([_toward(1.0), _toward(0.6, 0.8), _toward(0.0, 1.0)], dtype=np.float32)
    return LiveIndex(EMBEDDING_MODEL, units, vectors, {"እንዴት ንስሐ ይገባል": _toward(0.0, 1.0)})


class FakeGemini:
    """Answers like batchEmbedContents. ``replies`` holds failures to give first."""

    def __init__(self, *failures: Exception) -> None:
        self.failures = list(failures)
        self.bodies: list[dict] = []

    def post(self, model: str, method: str, body: dict) -> dict:
        assert (model, method) == (EMBEDDING_MODEL, "batchEmbedContents")
        self.bodies.append(body)
        if self.failures:
            raise self.failures.pop(0)
        return {"embeddings": [{"values": _toward(3.0, 4.0)} for _ in body["requests"]]}


def _embedder(client: FakeGemini) -> GeminiEmbedder:
    return GeminiEmbedder(KEY, client=client, sleeper=lambda seconds: None)


def test_the_closest_passages_come_first(index: LiveIndex) -> None:
    hits = index.search(_toward(1.0), top_k=2)
    assert [hit.page_start for hit in hits] == [1, 2]
    assert [hit.similarity_score for hit in hits] == pytest.approx([1.0, 0.6])
    assert hits[0].document_id == "meron" and hits[0].text.startswith("ሜሮን")


def test_an_index_reads_back_as_it_was_saved(index: LiveIndex, tmp_path: Path) -> None:
    index.save(tmp_path / "live")
    again = LiveIndex.load(tmp_path / "live")
    assert again.document_ids == {"meron", "tselot-slides"}
    assert again.texts() == index.texts()
    assert again.search(_toward(1.0), 3) == index.search(_toward(1.0), 3)
    assert again.title_vector("እንዴት ንስሐ ይገባል") == pytest.approx(_toward(0.0, 1.0))


def test_an_index_from_another_model_is_refused(index: LiveIndex, tmp_path: Path) -> None:
    """Numbers from two models cannot be compared: the search would look fine and be wrong."""

    LiveIndex("another-model", [_unit(1)], np.ones((1, 4), dtype=np.float32), {}).save(tmp_path)
    with pytest.raises(ValueError, match="another-model"):
        GeminiSearch(_embedder(FakeGemini()), LiveIndex.load(tmp_path))


def test_every_passage_needs_its_own_numbers() -> None:
    with pytest.raises(ValueError):
        LiveIndex(EMBEDDING_MODEL, [_unit(1), _unit(2)], np.ones((1, DIMENSION)), {})


def test_a_question_and_a_passage_are_marked_differently() -> None:
    """Google asks for this: a question should find its answer, not a similar question."""

    assert EMBEDDING_MODEL == "gemini-embedding-001"
    client = FakeGemini()
    embedder = _embedder(client)
    vector = embedder.embed([query_input("ሜሮን ምንድን ነው?"), passage_input("ምስጢረ ሜሮን", "ቅዱስ ቅብዕ")])[0]
    assert np.linalg.norm(vector) == pytest.approx(1.0)
    first, second = client.bodies[0]["requests"]
    assert first["content"]["parts"] == [{"text": "ሜሮን ምንድን ነው?"}]
    assert (first["taskType"], "title" in first) == ("RETRIEVAL_QUERY", False)
    assert second["content"]["parts"] == [{"text": "ቅዱስ ቅብዕ"}]
    assert (second["taskType"], second["title"]) == ("RETRIEVAL_DOCUMENT", "ምስጢረ ሜሮን")
    assert first["outputDimensionality"] == DIMENSION


def test_a_short_failure_is_tried_again() -> None:
    client = FakeGemini(GeminiTransportError("http", status_code=503))
    assert len(_embedder(client).embed([query_input("ሜሮን?")])) == 1
    assert len(client.bodies) == 2


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (GeminiTransportError("http", status_code=429, daily=True), "daily_limit"),
        (GeminiTransportError("http", status_code=403), "authentication"),
    ],
)
def test_a_lasting_failure_is_named_and_not_repeated(failure: Exception, code: str) -> None:
    client = FakeGemini(failure, failure, failure)
    with pytest.raises(GeminiAnswerError) as caught:
        _embedder(client).embed([query_input("ሜሮን?")])
    assert caught.value.code == code
    assert KEY not in str(caught.value) and "ሜሮን" not in str(caught.value)
    assert len(client.bodies) == 1


@pytest.mark.parametrize("reply", [{}, {"embeddings": []}, {"embeddings": [{"values": [1.0]}]}])
def test_an_unusable_reply_is_an_error_not_a_bad_search(reply: dict) -> None:
    client = FakeGemini()
    client.post = lambda model, method, body: reply
    with pytest.raises(GeminiAnswerError) as caught:
        _embedder(client).embed([query_input("ሜሮን?")])
    assert caught.value.code == "invalid_response"


def test_part_titles_are_ready_and_cost_no_request(index: LiveIndex) -> None:
    client = FakeGemini()
    search = GeminiSearch(_embedder(client), index)
    assert search.embed_title("እንዴት ንስሐ ይገባል") == pytest.approx(_toward(0.0, 1.0))
    assert client.bodies == []
    hits = search.search_vector(search.embed_query("ሜሮን?"), 1)
    assert len(client.bodies) == 1
    assert [hit.page_start for hit in hits] == [2]


def test_a_part_title_changed_after_the_index_was_made_still_works(index: LiveIndex) -> None:
    client = FakeGemini()
    vector = GeminiSearch(_embedder(client), index).embed_title("አዲስ ርዕስ")
    assert np.linalg.norm(vector) == pytest.approx(1.0)
    assert len(client.bodies) == 1
