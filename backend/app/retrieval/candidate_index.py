"""Build a candidate index next to the live one, without touching it.

Existing vectors are copied, not re-embedded, so earlier books keep exactly
the vectors the frozen baseline measured. New units are embedded in batches
and saved after each batch, so an interrupted build resumes.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from app.preparation.schemas import PreparedChunk
from app.retrieval.store import ChromaVectorStore

logger = logging.getLogger("tewahedo.retrieval")


def copy_vectors(source: ChromaVectorStore, target: ChromaVectorStore) -> int:
    """Copy every vector the target does not have yet. Returns how many."""

    if source.dimension != target.dimension or source.model_name != target.model_name:
        raise ValueError("source and target must use the same embedding model")
    existing = target.stored_ids()
    data = source._collection.get(include=["embeddings", "documents", "metadatas"])
    chunks: list[PreparedChunk] = []
    vectors: list[list[float]] = []
    for chunk_id, vector, text, metadata in zip(
        data["ids"], data["embeddings"], data["documents"], data["metadatas"], strict=True
    ):
        if chunk_id in existing:
            continue
        chunks.append(
            PreparedChunk(
                chunk_id=chunk_id,
                document_id=str(metadata["document_id"]),
                page_start=int(metadata["page_start"]),
                page_end=int(metadata["page_end"]),
                text=str(text),
                extraction_method=str(metadata["extraction_method"]),
                source_quality_score=float(metadata["source_quality_score"]),
            )
        )
        vectors.append([float(value) for value in vector])
    if chunks:
        target.upsert(chunks, vectors)
    return len(chunks)


def embed_missing(
    provider,
    target: ChromaVectorStore,
    units: Sequence[PreparedChunk],
    batch_size: int = 16,
) -> int:
    """Embed units that are new or whose text changed, saving after each batch."""

    stored = stored_texts(target)
    missing = [unit for unit in units if stored.get(unit.chunk_id) != unit.text]
    for start in range(0, len(missing), batch_size):
        batch = missing[start : start + batch_size]
        vectors = provider.embed_documents([unit.text for unit in batch]).vectors
        target.upsert(batch, vectors)
        logger.info("embedded %d/%d new units", start + len(batch), len(missing))
    return len(missing)


def stored_texts(store: ChromaVectorStore) -> dict[str, str]:
    data = store._collection.get(include=["documents"])
    return dict(zip(data["ids"], data["documents"], strict=True))


def prune_document(store: ChromaVectorStore, document_id: str, keep: set[str]) -> int:
    """Delete this document's vectors whose ids are not in ``keep``."""

    data = store._collection.get(where={"document_id": document_id}, include=[])
    stale = [chunk_id for chunk_id in data["ids"] if chunk_id not in keep]
    if stale:
        store._collection.delete(ids=stale)
    return len(stale)
