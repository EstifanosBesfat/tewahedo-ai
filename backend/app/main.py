"""FastAPI entrypoint for document ingestion and live answers."""

import hashlib
import os
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from app.answers.gemini import GeminiAnswerError, GeminiConfigError
from app.answers.live import answer_live_question, readiness, start_warm_up
from app.answers.schemas import GeneratedAnswer
from app.ingestion.extractor import IngestionError, ingest_pdf
from app.ingestion.schemas import ExtractedDocument, IngestRequest
from app.logging_config import configure_logging
from app.sources.registry import SourceRegistry

BACKEND_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = BACKEND_ROOT / "data" / "raw"
REGISTRY = SourceRegistry.load(BACKEND_ROOT / "data" / "sources" / "documents.json")
_verified_files: dict[str, bool] = {}
_verify_lock = threading.Lock()

MAX_QUESTION_LENGTH = 500
LOCAL_FRONTEND_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Load the retrieval model in the background so the first question is fast.

    Set TEWAHEDO_WARMUP=0 to skip it, for example while editing the frontend.
    """

    configure_logging()
    if os.environ.get("TEWAHEDO_WARMUP", "1").strip() != "0":
        start_warm_up()
    yield


app = FastAPI(
    title="Tewahedo AI",
    version="0.1.0",
    description=(
        "Document ingestion and cited answers for the Amharic Ethiopian "
        "Orthodox Tewahedo knowledge assistant."
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=LOCAL_FRONTEND_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class AnswerRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)

    @field_validator("question")
    @classmethod
    def reject_blank_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("question must not be empty")
        if len(cleaned) > MAX_QUESTION_LENGTH:
            raise ValueError("question is too long")
        return cleaned


class CitationResponse(BaseModel):
    document_id: str
    document_title: str | None
    source_filename: str
    parent_chunk_id: str
    page_start: int
    page_end: int
    printed_page_label: str | None
    pdf_url: str
    role: str
    excerpt: str


class DocumentSummary(BaseModel):
    document_id: str
    title: str | None
    title_status: str
    page_count: int
    authority_category: str
    site: str | None
    channel: str | None


class AnswerResponse(BaseModel):
    answer_text: str
    abstained: bool
    abstention_code: str
    model_name: str | None
    citations: list[CitationResponse]


def _answer_response(answer: GeneratedAnswer) -> AnswerResponse:
    return AnswerResponse(
        answer_text=answer.answer_text,
        abstained=answer.abstained,
        abstention_code=answer.abstention_code,
        model_name=answer.model_name,
        citations=[_citation_response(citation) for citation in answer.citations],
    )


def _citation_response(citation) -> CitationResponse:
    """Add the registered title, printed page label, and a PDF link.

    The printed label comes only from human-entered anchors; otherwise null.
    """

    title = None
    printed = None
    try:
        record = REGISTRY.get(citation.document_id)
        title = record.title
        printed = REGISTRY.page_label(citation.document_id, citation.page_start).printed_label
    except (KeyError, ValueError):
        pass
    return CitationResponse(
        document_id=citation.document_id,
        document_title=title,
        source_filename=citation.source_filename,
        parent_chunk_id=citation.parent_chunk_id,
        page_start=citation.page_start,
        page_end=citation.page_end,
        printed_page_label=printed,
        pdf_url=f"/documents/{citation.document_id}/file#page={citation.page_start}",
        role=citation.role,
        excerpt=citation.excerpt,
    )


def _answer_http_error(exc: GeminiConfigError | GeminiAnswerError) -> HTTPException:
    if isinstance(exc, GeminiConfigError):
        status_code = 503
    elif exc.code == "rate_limit":
        status_code = 429
    else:
        status_code = 502
    return HTTPException(
        status_code=status_code,
        detail={"code": exc.code, "message": str(exc)},
    )


@app.get("/health")
def health() -> dict[str, str]:
    """The API is up. ``resources`` is idle, loading, ready, or failed."""

    return {"status": "ok", "resources": readiness()}


@app.get("/documents", response_model=list[DocumentSummary])
def list_documents() -> list[DocumentSummary]:
    return [
        DocumentSummary(
            document_id=record.document_id,
            title=record.title,
            title_status=record.title_status,
            page_count=record.page_count,
            authority_category=record.authority_category,
            site=record.source.site,
            channel=record.source.channel,
        )
        for record in REGISTRY.documents
    ]


@app.get("/documents/{document_id}/file")
def document_file(document_id: str) -> FileResponse:
    """Serve a registered PDF inline, only while it matches its recorded hash."""

    try:
        record = REGISTRY.get(document_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="unknown document") from exc
    path = RAW_DIR / record.source_filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="the PDF is not on this computer")
    with _verify_lock:
        if document_id not in _verified_files:
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
            _verified_files[document_id] = digest.hexdigest() == record.sha256
    if not _verified_files[document_id]:
        raise HTTPException(status_code=409, detail="the PDF no longer matches the registry")
    return FileResponse(
        path,
        media_type="application/pdf",
        content_disposition_type="inline",
        filename=record.source_filename,
    )


@app.post("/ingest", response_model=ExtractedDocument)
def ingest_document(body: IngestRequest) -> ExtractedDocument:
    try:
        document, _output_path = ingest_pdf(body.filename)
    except IngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return document


@app.post("/answers", response_model=AnswerResponse)
def create_answer(body: AnswerRequest) -> AnswerResponse:
    try:
        answer = answer_live_question(body.question)
    except GeminiConfigError as exc:
        raise _answer_http_error(exc) from exc
    except GeminiAnswerError as exc:
        raise _answer_http_error(exc) from exc
    return _answer_response(answer)
