"""Import vectors embedded elsewhere (for example a free GPU notebook).

Nothing is written unless every check passes:

1. The ids are exactly the units being imported, no more and no fewer.
2. Every vector has the store's dimension and unit length.
3. A spot check re-embeds a few units on this machine with the pinned local
   model; each must match its imported vector (cosine >= 0.999). This catches
   a different model, revision, prompt, or normalization on the GPU side.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from app.preparation.schemas import PreparedChunk
from app.retrieval.store import ChromaVectorStore

SPOT_CHECK_MIN_COSINE = 0.999
NORM_TOLERANCE = 1e-3


class VectorImportError(ValueError):
    """The imported vectors failed a check; nothing was written."""


def import_vectors(
    store: ChromaVectorStore,
    units: Sequence[PreparedChunk],
    ids: Sequence[str],
    vectors: Sequence[Sequence[float]],
    local_provider,
    spot_check: int = 8,
) -> dict[str, float | int]:
    if len(ids) != len(vectors):
        raise VectorImportError("ids and vectors have different lengths")
    if len(set(ids)) != len(ids) or set(ids) != {unit.chunk_id for unit in units}:
        raise VectorImportError("imported ids do not match the units exactly")

    matrix = np.asarray(vectors, dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[1] != store.dimension:
        raise VectorImportError(f"expected dimension {store.dimension}")
    norms = np.linalg.norm(matrix, axis=1)
    if np.any(np.abs(norms - 1.0) > NORM_TOLERANCE):
        raise VectorImportError("vectors must be L2-normalized")

    by_id = {chunk_id: index for index, chunk_id in enumerate(ids)}
    ordered_units = sorted(units, key=lambda unit: by_id[unit.chunk_id])
    picks = np.linspace(0, len(ordered_units) - 1, num=min(spot_check, len(ordered_units)), dtype=int)
    sample = [ordered_units[int(i)] for i in sorted(set(picks.tolist()))]
    local = np.asarray(
        local_provider.embed_documents([unit.text for unit in sample]).vectors, dtype=np.float64
    )
    imported = matrix[[by_id[unit.chunk_id] for unit in sample]]
    cosines = np.sum(local * imported, axis=1) / (
        np.linalg.norm(local, axis=1) * np.linalg.norm(imported, axis=1)
    )
    minimum = float(cosines.min()) if len(cosines) else 1.0
    if minimum < SPOT_CHECK_MIN_COSINE:
        raise VectorImportError(
            f"spot check failed: imported vectors differ from the local model (min cosine {minimum:.4f})"
        )

    store.upsert(ordered_units, [matrix[by_id[u.chunk_id]].tolist() for u in ordered_units])
    return {"imported": len(ordered_units), "spot_checked": len(sample), "spot_check_min_cosine": minimum}
