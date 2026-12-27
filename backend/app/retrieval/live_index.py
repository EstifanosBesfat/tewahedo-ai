"""The searchable passages of the live books, with their meaning as numbers.

Two small files instead of a database: every passage is compared with the
question, which takes a few milliseconds for the books of the beta, and the
free host's little memory is enough. The files hold book text, so they stay
out of Git.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
from pydantic import BaseModel

from app.retrieval.schemas import SearchResult

_UNITS = "units.json"
_VECTORS = "vectors.npy"


class IndexUnit(BaseModel):
    chunk_id: str
    document_id: str
    page_start: int
    page_end: int
    text: str
    extraction_method: str
    source_quality_score: float


class _Contents(BaseModel):
    model_name: str
    units: list[IndexUnit]
    # Titles of book parts. Their numbers follow the units' in the same file.
    titles: list[str]


class LiveIndex:
    def __init__(
        self,
        model_name: str,
        units: Sequence[IndexUnit],
        vectors: np.ndarray,
        titles: Mapping[str, Sequence[float]],
    ) -> None:
        if len(units) != len(vectors):
            raise ValueError(f"{len(units)} passages but numbers for {len(vectors)}")
        self.model_name = model_name
        self.dimension = vectors.shape[1]
        self._units = list(units)
        self._vectors = np.asarray(vectors, dtype=np.float32)
        self._titles = {title: list(vector) for title, vector in titles.items()}

    @classmethod
    def load(cls, folder: Path) -> LiveIndex:
        contents = _Contents.model_validate_json((folder / _UNITS).read_bytes())
        vectors = np.load(folder / _VECTORS)
        count = len(contents.units)
        titles = dict(zip(contents.titles, vectors[count:].tolist(), strict=True))
        return cls(contents.model_name, contents.units, vectors[:count], titles)

    @staticmethod
    def is_saved_in(folder: Path) -> bool:
        return (folder / _VECTORS).is_file()

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        contents = _Contents(
            model_name=self.model_name, units=self._units, titles=list(self._titles)
        )
        (folder / _UNITS).write_text(contents.model_dump_json(), encoding="utf-8")
        rows = [self._vectors, *(np.array([row], np.float32) for row in self._titles.values())]
        np.save(folder / _VECTORS, np.concatenate(rows))

    @property
    def document_ids(self) -> frozenset[str]:
        return frozenset(unit.document_id for unit in self._units)

    def texts(self) -> list[tuple[str, str]]:
        """Every passage's id with its text."""

        return [(unit.chunk_id, unit.text) for unit in self._units]

    def title_vector(self, title: str) -> list[float] | None:
        return self._titles.get(title)

    def search(self, vector: Sequence[float], top_k: int) -> list[SearchResult]:
        """The closest passages, best first. All vectors have length 1."""

        scores = self._vectors @ np.asarray(vector, dtype=np.float32)
        best = np.argsort(-scores, kind="stable")[:top_k]
        return [
            SearchResult(
                similarity_score=float(np.clip(scores[row], -1.0, 1.0)),
                **self._units[row].model_dump(),
            )
            for row in best
        ]
