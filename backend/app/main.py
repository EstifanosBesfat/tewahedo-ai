"""FastAPI entrypoint for live answers and the book pages behind them.

On the internet, TEWAHEDO_REQUIRE_INVITE=1 closes everything except /health and
/session to people without an invite code. Books are added with scripts on the
lead's computer, never over the network.
"""

import hashlib
import hmac
import logging
import os
import threading
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, field_validator

from app.answers.gemini import GeminiAnswerError, GeminiConfigError
from app.answers.live import answer_live_question, live_document_ids, readiness, start_warm_up
from app.answers.schemas import GeneratedAnswer
from app.beta import BetaStore, LimitReached, Limits, Verdict, beta_location
from app.logging_config import configure_logging
from app.pictures import draw_page
from app.sources.positions import Box, PositionStore
from app.sources.registry import SourceRegistry

BACKEND_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = BACKEND_ROOT / "data" / "raw"
# Ready-made page pictures. The app on the internet has these and no PDFs.
PICTURES_DIR = BACKEND_ROOT / "data" / "pictures"
REGISTRY = SourceRegistry.load(BACKEND_ROOT / "data" / "sources" / "documents.json")
_verified_files: dict[str, bool] = {}
_verify_lock = threading.Lock()
POSITIONS = PositionStore(BACKEND_ROOT / "data" / "positions")

MAX_QUESTION_LENGTH = 500
BETA = BetaStore(beta_location())
OPEN_PATHS = {"/health", "/session"}
SIGN_IN_COOKIE = "tewahedo_sign_in"
SIGN_IN_SECONDS = 60 * 24 * 3600
# Used when no code is needed, on the lead's own computer.
LOCAL_PERSON = 0

logger = logging.getLogger("tewahedo.api")


def invite_required() -> bool:
    return os.environ.get("TEWAHEDO_REQUIRE_INVITE", "").strip() == "1"


def limits() -> Limits:
    """Today's limits. A misspelled number raises instead of meaning no limit."""

    per_person = int(os.environ.get("TEWAHEDO_QUESTIONS_PER_PERSON", "").strip() or 20)
    return Limits(
        questions_per_person=per_person if invite_required() else None,
        usd_per_day=float(os.environ.get("TEWAHEDO_DAILY_USD", "").strip() or 2.0),
    )


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Load the retrieval model in the background so the first question is fast.

    Set TEWAHEDO_WARMUP=0 to skip it, for example while editing the frontend.
    """

    configure_logging()
    limits()
    if invite_required() and not (
        os.environ.get("TEWAHEDO_DATABASE_URL") or os.environ.get("TEWAHEDO_STATE_DIR")
    ):
        raise RuntimeError("Set TEWAHEDO_DATABASE_URL: this disk would lose the testers' codes.")
    if os.environ.get("TEWAHEDO_WARMUP", "1").strip() != "0":
        start_warm_up()
    yield


app = FastAPI(
    title="Tewahedo AI",
    version="0.1.0",
    description="Cited answers for the Amharic Ethiopian Orthodox Tewahedo knowledge assistant.",
    lifespan=lifespan,
)


def _error(status_code: int, code: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code})


@app.middleware("http")
async def only_invited_people(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Closed by default: a new route is private until it is named in OPEN_PATHS."""

    request.state.person = LOCAL_PERSON
    if invite_required():
        token = request.cookies.get(SIGN_IN_COOKIE)
        request.state.person = await run_in_threadpool(BETA.person, token)
        # Online the server sits under /api, which is not part of the names in OPEN_PATHS.
        path = request.scope["path"].removeprefix(request.scope.get("root_path", ""))
        if request.state.person is None and path not in OPEN_PATHS:
            return JSONResponse({"detail": {"code": "sign_in"}}, status_code=401)
    return await call_next(request)


class SignInRequest(BaseModel):
    code: str = Field(max_length=100)


class SessionResponse(BaseModel):
    signed_in: bool


class FeedbackRequest(BaseModel):
    answer_id: str = Field(max_length=100)
    verdict: Verdict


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


class PageView(BaseModel):
    """A page picture and where the quote sits on it, as page fractions.

    ``boxes`` is empty when the quoted lines could not be located.
    """

    page: int
    image_url: str
    boxes: list[Box]


class CitationResponse(BaseModel):
    document_id: str
    document_title: str | None
    source_filename: str
    parent_chunk_id: str
    page_start: int
    page_end: int
    printed_page_label: str | None
    role: str
    excerpt: str
    relevance: str | None
    quotes: list[str]
    page_views: list[PageView]


class PointResponse(BaseModel):
    text: str
    citation: CitationResponse | None


class DocumentSummary(BaseModel):
    document_id: str
    title: str | None
    title_status: str
    page_count: int
    authority_category: str
    site: str | None
    channel: str | None


class AnswerResponse(BaseModel):
    answer_id: str
    answer_text: str
    abstained: bool
    abstention_code: str
    model_name: str | None
    citations: list[CitationResponse]
    points: list[PointResponse]


def _answer_response(answer: GeneratedAnswer) -> AnswerResponse:
    citations = [_citation_response(citation) for citation in answer.citations]
    pages = [f"{item.document_id}:{view.page}" for item in citations for view in item.page_views]
    return AnswerResponse(
        answer_id=BETA.record_answer(answer.abstention_code, pages),
        answer_text=answer.answer_text,
        abstained=answer.abstained,
        abstention_code=answer.abstention_code,
        model_name=answer.model_name,
        citations=citations,
        points=[
            PointResponse(
                text=point.text,
                citation=_citation_response(point.citation) if point.citation else None,
            )
            for point in answer.points
        ],
    )


def image_url(document_id: str, page: int) -> str:
    """The key opens this page only, so a reader cannot walk through a whole book."""

    return f"/documents/{document_id}/pages/{page}/image?key={BETA.page_key(document_id, page)}"


def _page_views(citation, sha256: str) -> list[PageView]:
    boxes: dict[int, list[Box]] = {}
    for quote in citation.quotes:
        located = POSITIONS.locate(
            citation.document_id, sha256, (citation.page_start, citation.page_end), quote
        )
        for page, page_boxes in located.items():
            boxes.setdefault(page, []).extend(page_boxes)
    return [
        PageView(
            page=page,
            image_url=image_url(citation.document_id, page),
            boxes=boxes.get(page, []),
        )
        for page in sorted(boxes) or [citation.page_start]
    ]


def _citation_response(citation) -> CitationResponse:
    """Add the registered title, printed page label, and the page pictures.

    The printed label comes only from human-entered anchors; otherwise null.
    """

    title = None
    printed = None
    sha256 = ""
    try:
        record = REGISTRY.get(citation.document_id)
        title = record.title
        sha256 = record.sha256
    except (KeyError, ValueError):
        pass
    page_views = _page_views(citation, sha256)
    try:
        printed = REGISTRY.page_label(citation.document_id, page_views[0].page).printed_label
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
        role=citation.role,
        excerpt=citation.excerpt,
        relevance=citation.relevance,
        quotes=citation.quotes,
        page_views=page_views,
    )


def _answer_http_error(exc: GeminiConfigError | GeminiAnswerError) -> HTTPException:
    if isinstance(exc, GeminiConfigError):
        status_code = 503
    elif exc.code in {"rate_limit", "daily_limit"}:
        status_code = 429
    else:
        status_code = 502
    logger.warning("answer failed code=%s", exc.code)
    return HTTPException(
        status_code=status_code,
        detail={"code": exc.code, "message": str(exc)},
    )


@app.get("/health")
def health() -> dict[str, str]:
    """The API is up. ``resources`` is idle, loading, ready, or failed."""

    return {"status": "ok", "resources": readiness()}


@app.get("/session")
def session(request: Request) -> SessionResponse:
    return SessionResponse(signed_in=request.state.person is not None)


@app.post("/session")
def sign_in(body: SignInRequest, response: Response) -> SessionResponse:
    token = BETA.sign_in(body.code)
    if token is None:
        raise _error(401, "wrong_code")
    response.set_cookie(
        SIGN_IN_COOKIE,
        token,
        max_age=SIGN_IN_SECONDS,
        httponly=True,
        secure=invite_required(),
        samesite="strict",
    )
    return SessionResponse(signed_in=True)


@app.get("/documents", response_model=list[DocumentSummary])
def list_documents() -> list[DocumentSummary]:
    """The books that can be searched. Others may be registered but not ready."""

    live = live_document_ids()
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
        if record.document_id in live
    ]


def _verified_pdf(document_id: str) -> Path:
    """Path of a registered PDF that still matches its hash."""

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
    return path


@app.get("/documents/{document_id}/pages/{page}/image")
def document_page_image(document_id: str, page: int, key: str = "") -> Response:
    """Picture of one PDF page, without any highlight drawn on it."""

    if not hmac.compare_digest(key.encode(), BETA.page_key(document_id, page).encode()):
        raise _error(403, "page_not_cited")
    ready = PICTURES_DIR / document_id / f"{page}.jpg"
    image = ready.read_bytes() if ready.is_file() else draw_page(_verified_pdf(document_id), page)
    if image is None:
        raise HTTPException(status_code=404, detail="unknown page")
    return Response(
        image, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"}
    )


@app.post("/answers", response_model=AnswerResponse)
def create_answer(body: AnswerRequest, request: Request) -> AnswerResponse:
    try:
        with BETA.question(request.state.person, limits()):
            answer = answer_live_question(body.question)
    except LimitReached as exc:
        raise _error(429, exc.code) from exc
    except GeminiConfigError as exc:
        raise _answer_http_error(exc) from exc
    except GeminiAnswerError as exc:
        raise _answer_http_error(exc) from exc
    return _answer_response(answer)


@app.post("/feedback", status_code=204)
def feedback(body: FeedbackRequest) -> None:
    if not BETA.record_feedback(body.answer_id, body.verdict):
        raise _error(404, "unknown_answer")
