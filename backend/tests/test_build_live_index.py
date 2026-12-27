"""Making the live index: a free key allows 1,000 texts a day, so the work can stop and go on."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.answers.gemini import GeminiAnswerError
from app.retrieval.gemini_search import DIMENSION
from app.retrieval.live_index import LiveIndex
from scripts.build_live_index import VectorCache, build, index_inputs


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def _unit(book: str, number: int, text: str) -> dict:
    parent = f"{book}:chunk-{number:04d}"
    return {
        "chunk_id": f"{parent}:unit-01", "document_id": book, "page_start": number,
        "page_end": number, "text": text, "extraction_method": "ocr", "source_quality_score": 90.0,
        "parent_chunk_id": parent, "parent_page_start": number, "parent_page_end": number,
        "token_length": 5,
    }


@pytest.fixture()
def data(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    records = []
    for book in ("meron", "big"):
        records.append(
            {
                "document_id": book, "title": f"የ{book} መጽሐፍ", "title_status": "working",
                "source_filename": f"{book}.pdf", "sha256": "0" * 64, "page_count": 3,
                "authority_category": "book", "source": {},
            }
        )
    _write(data / "sources" / "documents.json", {"documents": records})
    _write(data / "sources" / "corrections.json", {"corrections": []})
    _write(
        data / "processed" / "meron.retrieval-units.json",
        _units([_unit("meron", 1, "ሜሮን ቅዱስ ቅብዕ ነው።"), _unit("meron", 2, "www.ethiopianorthodox.org")]),
    )
    _write(data / "processed" / "meron.chunks.json", _chunks("meron", ["ሜሮን ቅዱስ ቅብዕ ነው።"]))
    _write(
        data / "processed" / "books" / "big" / "retrieval-units.json",
        _units([_unit("big", 1, "ክፍል አንድ"), _unit("big", 2, "ንስሐ መመለስ ነው።")]),
    )
    _write(
        data / "processed" / "books" / "big" / "chunks.json",
        _chunks("big", ["ክፍል አንድ\n\nእንዴት ንስሐ ይገባል?- ወደ ንስሐ", "ንስሐ መመለስ ነው።"]),
    )
    return data


def _units(units: list[dict]) -> dict:
    book = units[0]["document_id"]
    return {
        "document_id": book, "source_filename": f"{book}.pdf", "parent_chunk_count": len(units),
        "max_tokens": 512, "unit_count": len(units), "units": units,
    }


def _chunks(book: str, texts: list[str]) -> dict:
    return {
        "document_id": book,
        "source_filename": f"{book}.pdf",
        "chunks": [
            {
                "chunk_id": f"{book}:chunk-{number:04d}", "document_id": book, "page_start": number,
                "page_end": number, "text": text, "extraction_method": "ocr",
                "source_quality_score": 90,
            }
            for number, text in enumerate(texts, start=1)
        ],
    }


class FakeEmbedder:
    def __init__(self, allowed: int = 1_000) -> None:
        self.allowed = allowed
        self.seen: list[str] = []

    def embed(self, inputs: list[dict]) -> list[list[float]]:
        if len(self.seen) + len(inputs) > self.allowed:
            raise GeminiAnswerError("daily_limit", "used up")
        self.seen.extend(f"{item.get('title')} | {item['content']['parts'][0]['text']}" for item in inputs)
        return [[1.0] + [0.0] * (DIMENSION - 1) for _ in inputs]


def _build(data: Path, embedder: FakeEmbedder, books: list[str], batch: int = 20) -> int:
    cache = VectorCache(data / "vectors.jsonl")
    return build(data, books, data / "live", embedder, cache, batch=batch, sleeper=lambda s: None)


def test_every_passage_and_part_title_is_included(data: Path) -> None:
    embedder = FakeEmbedder()
    assert _build(data, embedder, ["meron", "big"]) == 0
    index = LiveIndex.load(data / "live")
    # A page that holds only the church site's address answers nothing.
    assert [chunk_id for chunk_id, _ in index.texts()] == [
        "meron:chunk-0001:unit-01", "big:chunk-0001:unit-01", "big:chunk-0002:unit-01",
    ]
    assert index.title_vector("እንዴት ንስሐ ይገባል")[0] == 1.0
    assert "የmeron መጽሐፍ | ሜሮን ቅዱስ ቅብዕ ነው።" in embedder.seen
    assert "None | እንዴት ንስሐ ይገባል" in embedder.seen


def test_a_used_up_day_leaves_no_half_index_and_the_next_day_goes_on(data: Path) -> None:
    first = FakeEmbedder(allowed=3)
    assert _build(data, first, ["meron", "big"], batch=1) == 1
    assert not (data / "live").exists()
    second = FakeEmbedder()
    assert _build(data, second, ["meron", "big"]) == 0
    assert len(second.seen) == 1
    assert not set(first.seen) & set(second.seen)


def test_a_new_book_costs_only_its_own_passages(data: Path) -> None:
    _build(data, FakeEmbedder(), ["meron"])
    embedder = FakeEmbedder()
    assert _build(data, embedder, ["meron", "big"]) == 0
    assert len(embedder.seen) == 3
    assert LiveIndex.load(data / "live").document_ids == {"meron", "big"}


def test_a_busy_minute_is_waited_out(data: Path) -> None:
    embedder = FakeEmbedder()
    works, waited = embedder.embed, []

    def busy_once(inputs: list[dict]) -> list[list[float]]:
        embedder.embed = works
        raise GeminiAnswerError("rate_limit", "busy")

    embedder.embed = busy_once
    cache = VectorCache(data / "vectors.jsonl")
    assert build(data, ["meron"], data / "live", embedder, cache, sleeper=waited.append) == 0
    assert len(waited) == 1


def test_a_book_without_prepared_passages_is_refused(data: Path) -> None:
    with pytest.raises(FileNotFoundError, match="unknown"):
        index_inputs(data, ["meron", "unknown"])
