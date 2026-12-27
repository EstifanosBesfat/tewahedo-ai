"""Answer one live question with the indexed corpus and Gemini.

The retrieval model and parent corpus load once, either in the background at
server startup (``start_warm_up``) or on the first question. The Gemini
provider loads on the first question, so a missing key never blocks search
from warming up. This module does not read or print the API key, and it
never logs question text: incognito questions must leave no trace.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Literal

from app.answers.gemini import GeminiAnswerProvider, gemini_provider_from_env
from app.answers.passages import (
    ParentCorpus,
    nearby_passages,
    passages_from_search_results,
)
from app.answers.schemas import AnswerGenerationRequest, GeneratedAnswer, SourcePassage
from app.answers.sections import (
    Section,
    choose_section,
    find_sections,
    is_list_question,
    section_passages,
)
from app.retrieval.runtime import create_bge_m3_service
from app.retrieval.service import RetrievalService
from app.retrieval.store import stored_document_ids
from app.retrieval.words import WordIndex
from app.sources.corrections import CorrectionList
from app.sources.registry import SourceRegistry

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROCESSED = BACKEND_ROOT / "data" / "processed"
REGISTRY_PATH = BACKEND_ROOT / "data" / "sources" / "documents.json"
CORRECTIONS_PATH = BACKEND_ROOT / "data" / "sources" / "corrections.json"
SEARCH_TOP_K = 60
MEANING_MATCHES = 8
WORD_MATCHES = 8
# A whole book part is long already, so it gets fewer extra passages.
WORD_MATCHES_WITH_SECTION = 3
# The three-book index in app.retrieval.runtime stays the evaluation baseline.
LIVE_VECTOR_STORE_PATH = BACKEND_ROOT / "data" / "vectorstore" / "bge-m3-6-books"


def corpus_paths(registry: SourceRegistry) -> list[Path]:
    """Parent-chunk files for every registered document that has been built.

    Small documents keep ``processed/<id>.chunks.json`` in git; large books
    are rebuilt into ``processed/books/<id>/chunks.json``.
    """

    paths: list[Path] = []
    for record in registry.documents:
        for candidate in (
            PROCESSED / f"{record.document_id}.chunks.json",
            PROCESSED / "books" / record.document_id / "chunks.json",
        ):
            if candidate.is_file():
                paths.append(candidate)
                break
    return paths


def vector_store_path() -> Path:
    """The live index unless TEWAHEDO_VECTOR_STORE names another one."""

    configured = os.environ.get("TEWAHEDO_VECTOR_STORE", "").strip()
    if not configured:
        return LIVE_VECTOR_STORE_PATH
    path = Path(configured)
    return path if path.is_absolute() else BACKEND_ROOT / path


@lru_cache(maxsize=1)
def live_document_ids() -> frozenset[str]:
    """The books readers can search. Known before the search model has loaded."""

    return stored_document_ids(vector_store_path())


ResourceState = Literal["idle", "loading", "ready", "failed"]

logger = logging.getLogger("tewahedo.answers")

_lock = threading.Lock()
_state: ResourceState = "idle"
_provider: GeminiAnswerProvider | None = None
_corpus: ParentCorpus | None = None
_service: RetrievalService | None = None
_sections: list[Section] | None = None
_words: WordIndex | None = None


def readiness() -> ResourceState:
    """Report whether the retrieval model and corpus are loaded."""

    return _state


def warm_up() -> None:
    """Load the retrieval model and corpus. Failures are logged, not raised."""

    global _state
    started = time.perf_counter()
    try:
        _retrieval_resources()
    except Exception:
        _state = "failed"
        logger.exception("retrieval warm-up failed")
        return
    logger.info("retrieval warm-up finished in %.1fs", time.perf_counter() - started)


def start_warm_up() -> threading.Thread:
    thread = threading.Thread(target=warm_up, name="tewahedo-warm-up", daemon=True)
    thread.start()
    return thread


def build_request(question: str) -> AnswerGenerationRequest:
    """Search the local index and collect everything Gemini will read."""

    cleaned = question.strip()
    if not cleaned:
        raise ValueError("question must not be empty")
    corpus, service = _retrieval_resources()
    hits = service.search(cleaned, top_k=SEARCH_TOP_K)
    ranked = passages_from_search_results(hits, corpus, width=MEANING_MATCHES)
    passages = ranked[:5]
    section = _whole_section(cleaned, passages, corpus, service)
    word_matches = _word_matches(
        cleaned, corpus, service, WORD_MATCHES_WITH_SECTION if section else WORD_MATCHES
    )
    return AnswerGenerationRequest(
        question_id="ad-hoc",
        question=cleaned,
        language="am",
        passages=passages,
        section=section,
        nearby=[] if section else nearby_passages(passages, corpus),
        more_passages=word_matches if section else [*ranked, *word_matches],
    )


def answer_live_question(question: str) -> GeneratedAnswer:
    """Search the local index and ask Gemini, using the same path as the script."""

    if not question.strip():
        raise ValueError("question must not be empty")
    provider = _answer_provider()
    started = time.perf_counter()
    request = build_request(question)
    searched = time.perf_counter()
    answer = provider.generate(request)
    section = request.section
    logger.info(
        "answer question_chars=%d passages=%s more=%s section=%s cited=%s "
        "abstention=%s corrected=%d "
        "search_s=%.2f generate_s=%.2f",
        len(request.question),
        [passage.parent_chunk_id for passage in request.passages],
        [passage.parent_chunk_id for passage in request.more_passages],
        f"{section[0].parent_chunk_id}+{len(section)}" if section else None,
        [citation.parent_chunk_id for citation in answer.citations],
        answer.abstention_code,
        answer.corrected_claims,
        searched - started,
        time.perf_counter() - searched,
    )
    return answer


def _word_matches(
    question: str,
    corpus: ParentCorpus,
    service: RetrievalService,
    limit: int,
) -> list[SourcePassage]:
    """Passages that share words with the question. They never replace the others."""

    global _words
    if _words is None:
        _words = WordIndex(service.vector_store.texts())
    parent_ids = _words.parents(question, limit)
    return [corpus.passage(rank, item, []) for rank, item in enumerate(parent_ids, start=1)]


def _whole_section(
    question: str,
    passages: list[SourcePassage],
    corpus: ParentCorpus,
    service: RetrievalService,
) -> list[SourcePassage]:
    global _sections
    if not is_list_question(question):
        return []
    if _sections is None:
        _sections = find_sections(corpus)
    chosen = choose_section(
        question, passages, _sections, service.embedding_provider.embed_query
    )
    return section_passages(chosen, corpus) if chosen else []


def _retrieval_resources() -> tuple[ParentCorpus, RetrievalService]:
    global _state, _corpus, _service
    with _lock:
        if _corpus is None or _service is None:
            _state = "loading"
            try:
                if _corpus is None:
                    stored = ParentCorpus.load_many(
                        corpus_paths(SourceRegistry.load(REGISTRY_PATH))
                    )
                    _corpus = CorrectionList.load(CORRECTIONS_PATH).apply(stored)
                if _service is None:
                    _service = create_bge_m3_service(persist_path=vector_store_path())
            except Exception:
                _state = "failed"
                raise
        _state = "ready"
        return _corpus, _service


def _answer_provider() -> GeminiAnswerProvider:
    global _provider
    with _lock:
        if _provider is None:
            _provider = gemini_provider_from_env()
        return _provider
