"""Building a candidate index: copy existing vectors, embed only what is new."""

from __future__ import annotations

from pathlib import Path

from app.preparation.schemas import PreparedChunk
from app.retrieval.candidate_index import copy_vectors, embed_missing
from app.retrieval.schemas import EmbeddingBatch
from app.retrieval.store import ChromaVectorStore


def chunk(chunk_id: str, text: str = "ቃል") -> PreparedChunk:
    return PreparedChunk(
        chunk_id=chunk_id,
        document_id=chunk_id.split(":")[0],
        page_start=1,
        page_end=1,
        text=text,
        extraction_method="ocr",
        source_quality_score=80.0,
    )


class CountingProvider:
    model_name = "fake"
    dimension = 3

    def __init__(self) -> None:
        self.embedded: list[str] = []

    def embed_documents(self, texts):
        self.embedded.extend(texts)
        return EmbeddingBatch(
            vectors=[[1.0, 0.0, 0.0] for _ in texts],
            token_lengths=[1 for _ in texts],
            window_counts=[1 for _ in texts],
        )


def store(path: Path) -> ChromaVectorStore:
    return ChromaVectorStore(persist_path=path, collection_name="candidate-test", model_name="fake", dimension=3)


def test_copy_vectors_moves_text_metadata_and_vectors(tmp_path: Path) -> None:
    source = store(tmp_path / "live")
    source.upsert([chunk("a:unit-01", "አንድ"), chunk("b:unit-01", "ሁለት")], [[0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    target = store(tmp_path / "candidate")
    assert copy_vectors(source, target) == 2
    assert target.stored_ids() == {"a:unit-01", "b:unit-01"}
    hit = target.search([0.0, 0.0, 1.0], 1)[0]
    assert (hit.chunk_id, hit.text, hit.source_quality_score) == ("b:unit-01", "ሁለት", 80.0)
    assert copy_vectors(source, target) == 0


def test_embed_missing_skips_stored_units_and_resumes(tmp_path: Path) -> None:
    target = store(tmp_path / "candidate")
    provider = CountingProvider()
    units = [chunk(f"book:p0015-0{i}:unit-01", f"ቃል{i}") for i in range(1, 6)]
    assert embed_missing(provider, target, units[:2], batch_size=2) == 2
    assert embed_missing(provider, target, units, batch_size=2) == 3
    assert provider.embedded == [f"ቃል{i}" for i in range(1, 6)]
    assert target.count == 5


def test_embed_missing_re_embeds_a_unit_whose_text_changed(tmp_path: Path) -> None:
    target = store(tmp_path / "candidate")
    provider = CountingProvider()
    embed_missing(provider, target, [chunk("book:p0015-01:unit-01", "አጭር")], batch_size=2)
    grown = chunk("book:p0015-01:unit-01", "አጭር ረጅም ሆነ")
    assert embed_missing(provider, target, [grown], batch_size=2) == 1
    assert target.search([1.0, 0.0, 0.0], 1)[0].text == "አጭር ረጅም ሆነ"


def test_prune_removes_units_of_a_rebuilt_book_only(tmp_path: Path) -> None:
    from app.retrieval.candidate_index import prune_document

    target = store(tmp_path / "candidate")
    provider = CountingProvider()
    embed_missing(
        provider,
        target,
        [chunk("book:p0015-01:unit-01"), chunk("book:p0015-01:unit-02"), chunk("other:chunk-0001:unit-01")],
    )
    removed = prune_document(target, "book", keep={"book:p0015-01:unit-01"})
    assert removed == 1
    assert target.stored_ids() == {"book:p0015-01:unit-01", "other:chunk-0001:unit-01"}
