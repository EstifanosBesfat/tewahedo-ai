"""FastAPI entrypoint for document ingestion and live answers."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from app.answers.gemini import GeminiAnswerError, GeminiConfigError
from app.answers.live import answer_live_question, readiness, start_warm_up
from app.answers.schemas import GeneratedAnswer
from app.ingestion.extractor import IngestionError, ingest_pdf
from app.ingestion.schemas import ExtractedDocument, IngestRequest
from app.logging_config import configure_logging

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
    source_filename: str
    parent_chunk_id: str
    page_start: int
    page_end: int
    role: str
    excerpt: str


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
        citations=[
            CitationResponse(
                document_id=citation.document_id,
                source_filename=citation.source_filename,
                parent_chunk_id=citation.parent_chunk_id,
                page_start=citation.page_start,
                page_end=citation.page_end,
                role=citation.role,
                excerpt=citation.excerpt,
            )
            for citation in answer.citations
        ],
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
