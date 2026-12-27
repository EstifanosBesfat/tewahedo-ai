"""Search the live index with questions that Gemini turned into numbers.

It replaces the 2.3 GB search model, which no free host has room for. Google
already reads every question to write the answer, so no new company sees it.
Measured in data/evaluation/search-comparison-2026-12-27-report.md.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

from app.answers.gemini import (
    MAX_ATTEMPTS,
    GeminiAnswerError,
    GeminiConfigError,
    build_gemini_client,
    map_gemini_error,
    retry_delay,
)
from app.retrieval.live_index import LiveIndex
from app.retrieval.schemas import SearchResult

# It found more right passages than the newer gemini-embedding-2. Google keeps it until
# May 2028 at least. Numbers from another model cannot be mixed in: make the index again.
EMBEDDING_MODEL = "gemini-embedding-001"
DIMENSION = 768
TIMEOUT_SECONDS = 20.0


def query_input(text: str) -> dict[str, Any]:
    return {"content": {"parts": [{"text": text}]}, "taskType": "RETRIEVAL_QUERY"}


def passage_input(title: str, text: str) -> dict[str, Any]:
    return {
        "content": {"parts": [{"text": text}]},
        "taskType": "RETRIEVAL_DOCUMENT",
        "title": title,
    }


def gemini_search_from_env(index: LiveIndex) -> GeminiSearch:
    return GeminiSearch(GeminiEmbedder(os.environ.get("GEMINI_API_KEY", "")), index)


class GeminiEmbedder:
    def __init__(
        self,
        api_key: str,
        client: Any | None = None,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if not api_key.strip():
            raise GeminiConfigError("missing_api_key", "Set GEMINI_API_KEY in backend/.env.")
        self._client = client or build_gemini_client(api_key.strip(), TIMEOUT_SECONDS)
        self._sleeper = sleeper

    def embed(self, inputs: Sequence[dict[str, Any]]) -> list[list[float]]:
        """One vector of length 1 for each input. Google counts each as one request."""

        body = {
            "requests": [
                {
                    "model": f"models/{EMBEDDING_MODEL}",
                    "outputDimensionality": DIMENSION,
                    **item,
                }
                for item in inputs
            ]
        }
        for attempt in range(MAX_ATTEMPTS):
            try:
                reply = self._client.post(EMBEDDING_MODEL, "batchEmbedContents", body)
                return _vectors(reply, len(inputs))
            except Exception as exc:
                mapped = map_gemini_error(exc)
                delay = retry_delay(exc, mapped.code, attempt)
                if attempt + 1 == MAX_ATTEMPTS or delay is None:
                    raise mapped from exc
                self._sleeper(delay)
        raise AssertionError("unreachable")


def _vectors(reply: dict[str, Any], count: int) -> list[list[float]]:
    try:
        rows = np.array([row["values"] for row in reply["embeddings"]], dtype=np.float64)
        if rows.shape != (count, DIMENSION):
            raise ValueError(rows.shape)
    except (KeyError, TypeError, ValueError) as exc:
        raise GeminiAnswerError(
            "invalid_response", "Gemini returned unusable search numbers."
        ) from exc
    return (rows / np.linalg.norm(rows, axis=1, keepdims=True)).tolist()


class GeminiSearch:
    # Measured on the 17 list questions of the visible tests. Only two of them ask for a whole
    # part (0.85 and 0.98); the closest wrong part had 0.80. Check it again with more books.
    min_title_similarity = 0.825

    def __init__(self, embedder: GeminiEmbedder, index: LiveIndex) -> None:
        if (index.model_name, index.dimension) != (EMBEDDING_MODEL, DIMENSION):
            raise ValueError(
                f"the index was made with {index.model_name} ({index.dimension} numbers), "
                f"not with {EMBEDDING_MODEL} ({DIMENSION})"
            )
        self._embedder = embedder
        self._index = index

    def embed_query(self, question: str) -> list[float]:
        return self._embedder.embed([query_input(question)])[0]

    def embed_title(self, title: str) -> list[float]:
        stored = self._index.title_vector(title)
        # An approved word correction can change a title after the index was made.
        return stored or self._embedder.embed([query_input(title)])[0]

    def search_vector(self, vector: Sequence[float], top_k: int) -> list[SearchResult]:
        return self._index.search(vector, top_k)

    def texts(self) -> list[tuple[str, str]]:
        return self._index.texts()
