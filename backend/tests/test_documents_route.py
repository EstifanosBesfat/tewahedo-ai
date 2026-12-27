"""Registered documents are listed and served; citations link to the PDF page."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.answers.schemas import Citation, GeneratedAnswer
from app.sources.positions import PositionStore
from app.sources.registry import SourceRegistry

PDF_BYTES = b"%PDF-1.4\n% test\n"


@pytest.fixture()
def registry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "meron.pdf").write_bytes(PDF_BYTES)
    (raw / "changed.pdf").write_bytes(b"changed")
    good = hashlib.sha256(PDF_BYTES).hexdigest()
    documents = [
        {
            "document_id": "meron",
            "title": "ምስጢረ ሜሮን",
            "title_status": "verified",
            "source_filename": "meron.pdf",
            "sha256": good,
            "page_count": 2,
            "authority_category": "website_printout",
            "source": {"channel": "website", "site": "ethiopianorthodox.org"},
            "page_anchors": [{"pdf_page": 1, "printed_label": "፩", "style": "ethiopic"}],
        },
        {
            "document_id": "changed",
            "title": None,
            "title_status": "unknown",
            "source_filename": "changed.pdf",
            "sha256": good,
            "page_count": 1,
            "authority_category": "book",
            "source": {},
        },
        {
            "document_id": "missing",
            "title": "x",
            "title_status": "working",
            "source_filename": "missing.pdf",
            "sha256": good,
            "page_count": 1,
            "authority_category": "book",
            "source": {},
        },
    ]
    path = tmp_path / "documents.json"
    path.write_text(json.dumps({"documents": documents}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(main, "REGISTRY", SourceRegistry.load(path))
    monkeypatch.setattr(main, "RAW_DIR", raw)
    monkeypatch.setattr(main, "_verified_files", {})
    monkeypatch.setattr(main, "live_document_ids", lambda: {"meron"})
    return raw


def test_lists_registered_documents(registry: Path) -> None:
    body = TestClient(main.app).get("/documents").json()
    meron = next(item for item in body if item["document_id"] == "meron")
    assert meron == {
        "document_id": "meron",
        "title": "ምስጢረ ሜሮን",
        "title_status": "verified",
        "page_count": 2,
        "authority_category": "website_printout",
        "site": "ethiopianorthodox.org",
        "channel": "website",
    }


@pytest.mark.parametrize(
    ("document_id", "status"),
    [("unknown", 404), ("missing", 404), ("changed", 409)],
)
def test_refuses_unknown_missing_or_changed_files(registry: Path, document_id: str, status: int) -> None:
    assert TestClient(main.app).get(main.image_url(document_id, 1)).status_code == status


def test_answer_citations_link_to_the_cited_pdf_page(registry: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    answer = GeneratedAnswer(
        question_id="ad-hoc",
        language="am",
        answer_text="ሜሮን ቅዱስ ቅብዕ ነው።",
        abstained=False,
        abstention_code="none",
        citations=[
            Citation(
                document_id="meron",
                source_filename="meron.pdf",
                parent_chunk_id="meron:chunk-0001",
                page_start=1,
                page_end=2,
                excerpt="ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።",
                role="supports_answer",
            )
        ],
        supporting_parent_chunk_ids=["meron:chunk-0001"],
        rejected_citation_ids=[],
        provider_name="gemini",
        model_name="gemini-3.5-flash",
    )
    monkeypatch.setattr(main, "answer_live_question", lambda question: answer)
    citation = TestClient(main.app).post("/answers", json={"question": "ሜሮን ምንድን ነው?"}).json()["citations"][0]
    assert citation["document_title"] == "ምስጢረ ሜሮን"
    assert citation["printed_page_label"] == "፩"
    assert citation["page_start"] == 1


def test_citations_carry_the_quoted_lines_and_open_their_page(
    registry: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = {
        "document_id": "meron",
        "sha256": hashlib.sha256(PDF_BYTES).hexdigest(),
        "pages": [
            {"pdf_page": 1, "image_size": [100, 100], "lines": [[["ርዕስ", 1, 1, 9, 9]]]},
            {"pdf_page": 2, "image_size": [100, 100], "lines": [[["ቅዱስቅብዕነዉ", 10, 20, 50, 30]]]},
        ],
    }
    (tmp_path / "meron.json").write_text(json.dumps(body), encoding="utf-8")
    monkeypatch.setattr(main, "POSITIONS", PositionStore(tmp_path))
    quote = "ቅዱስ ቅብዕ ነዉ።"
    answer = GeneratedAnswer(
        question_id="ad-hoc",
        language="am",
        answer_text="ሜሮን ቅዱስ ቅብዕ ነው።",
        abstained=False,
        abstention_code="none",
        citations=[
            Citation(
                document_id="meron",
                source_filename="meron.pdf",
                parent_chunk_id="meron:chunk-0001",
                page_start=1,
                page_end=2,
                excerpt=quote,
                role="supports_answer",
                relevance="high",
                quotes=[quote],
            )
        ],
        supporting_parent_chunk_ids=["meron:chunk-0001"],
        rejected_citation_ids=[],
        provider_name="gemini",
    )
    monkeypatch.setattr(main, "answer_live_question", lambda question: answer)
    citation = TestClient(main.app).post("/answers", json={"question": "ሜሮን?"}).json()["citations"][0]
    assert citation["relevance"] == "high"
    assert citation["quotes"] == [quote]
    assert citation["page_views"] == [
        {
            "page": 2,
            "image_url": main.image_url("meron", 2),
            "boxes": [[0.1, 0.2, 0.5, 0.3]],
        }
    ]


def test_page_image_is_a_small_picture_of_an_existing_page(registry: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pymupdf.open() as document:
        document.new_page()
        document.save(registry / "meron.pdf")
    monkeypatch.setattr(main, "_verified_files", {"meron": True})
    client = TestClient(main.app)
    response = client.get(main.image_url("meron", 1))
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content.startswith(b"\xff\xd8")
    assert client.get(main.image_url("meron", 0)).status_code == 404
    assert client.get(main.image_url("meron", 2)).status_code == 404
    assert client.get(main.image_url("changed", 1)).status_code == 409


def test_a_ready_picture_is_used_instead_of_the_pdf(
    registry: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Online there are only pictures: drawing is slow there, and whole books stay at home."""

    (tmp_path / "pictures" / "missing").mkdir(parents=True)
    (tmp_path / "pictures" / "missing" / "1.jpg").write_bytes(b"\xff\xd8 ready")
    monkeypatch.setattr(main, "PICTURES_DIR", tmp_path / "pictures")
    client = TestClient(main.app)
    response = client.get(main.image_url("missing", 1))
    assert (response.status_code, response.content) == (200, b"\xff\xd8 ready")
    assert response.headers["content-type"] == "image/jpeg"
    assert client.get(main.image_url("missing", 2)).status_code == 404
