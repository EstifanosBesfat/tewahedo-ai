"""Indexing and semantic-search orchestration."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from app.preparation.schemas import PreparedDocument
from app.retrieval.embeddings import EmbeddingProvider
from app.retrieval.schemas import IndexingReport, SearchResult, TokenLimitItem
from app.retrieval.store import ChromaVectorStore

_URL_ONLY_FETCH_PADDING = 8


class RetrievalService:
    # Measured in docs/superpowers/specs/2026-12-22-whole-section-answers-design.md.
    min_title_similarity = 0.70

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: ChromaVectorStore,
    ) -> None:
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store

    def index_document(self, source_path: Path) -> IndexingReport:
        document = PreparedDocument.model_validate_json(
            source_path.read_text(encoding="utf-8")
        )
        texts = [chunk.text for chunk in document.chunks]
        batch = self.embedding_provider.embed_documents(texts)
        self.vector_store.upsert(document.chunks, batch.vectors)

        token_lengths = batch.token_lengths
        over_limit = [
            TokenLimitItem(
                identifier=chunk.chunk_id,
                token_length=token_length,
                window_count=window_count,
            )
            for chunk, token_length, window_count in zip(
                document.chunks,
                token_lengths,
                batch.window_counts,
                strict=True,
            )
            if token_length > self.embedding_provider.max_tokens
        ]
        return IndexingReport(
            model_name=self.embedding_provider.model_name,
            collection_name=self.vector_store.collection_name,
            source_path=str(source_path),
            requested_chunks=len(document.chunks),
            indexed_chunks=len(batch.vectors),
            collection_count=self.vector_store.count,
            max_model_tokens=self.embedding_provider.max_tokens,
            minimum_token_length=min(token_lengths, default=0),
            maximum_token_length=max(token_lengths, default=0),
            over_limit_chunks=over_limit,
        )

    def search(self, query: str, top_k: int = 5) -> list[SearchResult]:
        normalized = query.strip()
        if not normalized:
            raise ValueError("query must not be empty")
        return self.search_vector(self.embed_query(normalized), top_k)

    def embed_query(self, query: str) -> list[float]:
        return self.embedding_provider.embed_query(query)

    embed_title = embed_query

    def texts(self) -> list[tuple[str, str]]:
        return self.vector_store.texts()

    def search_vector(self, query_vector: Sequence[float], top_k: int) -> list[SearchResult]:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        available = self.vector_store.count
        if available == 0:
            return []
        from app.retrieval.hybrid_experiment import is_url_only_passage

        fetch = min(available, top_k + _URL_ONLY_FETCH_PADDING)
        hits = [
            hit
            for hit in self.vector_store.search(query_vector, fetch)
            if not is_url_only_passage(hit.text)
        ]
        return hits[:top_k]
