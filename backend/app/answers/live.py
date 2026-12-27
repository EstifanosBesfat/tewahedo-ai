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
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from app.answers.env import load_backend_env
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
    section_passages,
)
from app.retrieval.gemini_search import GeminiSearch, gemini_search_from_env
from app.retrieval.live_index import LiveIndex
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

    folder = vector_store_path()
    if LiveIndex.is_saved_in(folder):
        return LiveIndex.load(folder).document_ids
    return stored_document_ids(folder)


Search = RetrievalService | GeminiSearch


def open_search(folder: Path) -> Search:
    """A small index made with Gemini needs no search model; a Chroma folder needs BGE-M3."""

    if LiveIndex.is_saved_in(folder):
        load_backend_env()
        return gemini_search_from_env(LiveIndex.load(folder))
    # Only here: the small server online has no search model.
    from app.retrieval.runtime import create_bge_m3_service

    return create_bge_m3_service(persist_path=folder)


ResourceState = Literal["idle", "loading", "ready", "failed"]

logger = logging.getLogger("tewahedo.answers")

_lock = threading.Lock()
_state: ResourceState = "idle"
_provider: GeminiAnswerProvider | None = None


@dataclass(frozen=True)
class Resources:
    """Everything that is slow to make. It is made once, before the first question."""

    corpus: ParentCorpus
    search: Search
    words: WordIndex
    sections: list[Section]


_resources: Resources | None = None


def readiness() -> ResourceState:
    """Report whether the retrieval model and corpus are loaded."""

    return _state


def warm_up() -> None:
    """Load the retrieval model and corpus. Failures are logged, not raised."""

    global _state
    started = time.perf_counter()
    try:
        _loaded_resources()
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
    resources = _loaded_resources()
    corpus = resources.corpus
    asked = resources.search.embed_query(cleaned)
    hits = resources.search.search_vector(asked, top_k=SEARCH_TOP_K)
    ranked = passages_from_search_results(hits, corpus, width=MEANING_MATCHES)
    passages = ranked[:5]
    section = _whole_section(cleaned, asked, passages, resources)
    word_matches = _word_matches(
        cleaned, resources, WORD_MATCHES_WITH_SECTION if section else WORD_MATCHES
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


def _word_matches(question: str, resources: Resources, limit: int) -> list[SourcePassage]:
    """Passages that share words with the question. They never replace the others."""

    parent_ids = resources.words.parents(question, limit)
    return [resources.corpus.passage(rank, item, []) for rank, item in enumerate(parent_ids, start=1)]


def _whole_section(
    question: str,
    question_vector: list[float],
    passages: list[SourcePassage],
    resources: Resources,
) -> list[SourcePassage]:
    chosen = choose_section(
        question,
        passages,
        resources.sections,
        question_vector,
        resources.search.embed_title,
        resources.search.min_title_similarity,
    )
    return section_passages(chosen, resources.corpus) if chosen else []


def _loaded_resources() -> Resources:
    global _state, _resources
    with _lock:
        if _resources is None:
            _state = "loading"
            try:
                stored = ParentCorpus.load_many(corpus_paths(SourceRegistry.load(REGISTRY_PATH)))
                corpus = CorrectionList.load(CORRECTIONS_PATH).apply(stored)
                search = open_search(vector_store_path())
                _resources = Resources(
                    corpus, search, WordIndex(search.texts()), find_sections(corpus)
                )
            except Exception:
                _state = "failed"
                raise
        _state = "ready"
        return _resources


def _answer_provider() -> GeminiAnswerProvider:
    global _provider
    with _lock:
        if _provider is None:
            _provider = gemini_provider_from_env()
        return _provider
