"""Vectors embedded elsewhere (a GPU notebook) are imported only when they check out."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.preparation.schemas import PreparedChunk
from app.retrieval.schemas import EmbeddingBatch
from app.retrieval.store import ChromaVectorStore
from app.retrieval.vector_import import VectorImportError, import_vectors


def unit(i: int) -> PreparedChunk:
    return PreparedChunk(
        chunk_id=f"book:p0015-{i:02d}:unit-01",
        document_id="book",
        page_start=15,
        page_end=15,
        text=f"ቃል{i}",
        extraction_method="ocr",
        source_quality_score=80.0,
    )


def vector_for(text: str) -> list[float]:
    seed = sum(ord(c) for c in text)
    raw = np.random.default_rng(seed).normal(size=4)
    return (raw / np.linalg.norm(raw)).tolist()


class LocalProvider:
    model_name = "fake-model"
    dimension = 4

    def embed_documents(self, texts):
        return EmbeddingBatch(
            vectors=[vector_for(t) for t in texts],
            token_lengths=[1 for _ in texts],
            window_counts=[1 for _ in texts],
        )


def store(path: Path) -> ChromaVectorStore:
    return ChromaVectorStore(persist_path=path, collection_name="import-test", model_name="fake-model", dimension=4)


@pytest.fixture()
def units() -> list[PreparedChunk]:
    return [unit(i) for i in range(1, 7)]


def test_imports_when_ids_shapes_and_spot_check_agree(tmp_path: Path, units) -> None:
    target = store(tmp_path / "s")
    vectors = [vector_for(u.text) for u in units]
    report = import_vectors(target, units, [u.chunk_id for u in units], vectors, LocalProvider(), spot_check=3)
    assert report["imported"] == 6
    assert report["spot_check_min_cosine"] > 0.999
    assert target.count == 6


def test_refuses_vectors_from_a_different_model(tmp_path: Path, units) -> None:
    target = store(tmp_path / "s")
    other = [vector_for(u.text + "x") for u in units]
    with pytest.raises(VectorImportError, match="spot check"):
        import_vectors(target, units, [u.chunk_id for u in units], other, LocalProvider(), spot_check=3)
    assert target.count == 0


def test_refuses_missing_or_extra_ids(tmp_path: Path, units) -> None:
    vectors = [vector_for(u.text) for u in units]
    ids = [u.chunk_id for u in units]
    with pytest.raises(VectorImportError, match="ids"):
        import_vectors(store(tmp_path / "s"), units, ids[:-1], vectors[:-1], LocalProvider())
    with pytest.raises(VectorImportError, match="ids"):
        import_vectors(store(tmp_path / "t"), units[:-1], ids, vectors, LocalProvider())


def test_refuses_wrong_dimension_or_unnormalized_vectors(tmp_path: Path, units) -> None:
    ids = [u.chunk_id for u in units]
    short = [vector_for(u.text)[:3] for u in units]
    with pytest.raises(VectorImportError, match="dimension"):
        import_vectors(store(tmp_path / "s"), units, ids, short, LocalProvider())
    scaled = [[2 * x for x in vector_for(u.text)] for u in units]
    with pytest.raises(VectorImportError, match="normalized"):
        import_vectors(store(tmp_path / "t"), units, ids, scaled, LocalProvider())
