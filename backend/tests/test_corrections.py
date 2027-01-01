"""Approved word corrections are laid over the stored text, which never changes."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

import app.answers.live as live
from app.answers.passages import ParentCorpus
from app.sources.corrections import Correction, CorrectionList

STORED = "ሜሮን ሲቀባም ከመንፈስ ቅዱስ መወስዱ ይረጋገጥለታል።"


def _corpus() -> ParentCorpus:
    chunk = {
        "document_id": "meron",
        "page_start": 1,
        "page_end": 1,
        "extraction_method": "ocr",
        "source_quality_score": 80,
    }
    return ParentCorpus(
        {
            "document_id": "meron",
            "source_filename": "meron.pdf",
            "chunks": [
                {**chunk, "chunk_id": "meron:chunk-0001", "text": STORED},
                {**chunk, "chunk_id": "meron:chunk-0002", "text": STORED, "page_start": 2, "page_end": 2},
            ],
        }
    )


def _correction(**changes: object) -> Correction:
    fields: dict[str, object] = {
        "document_id": "meron",
        "pdf_page": 1,
        "old": "ከመንፈስ ቅዱስ መወስዱ",
        "new": "ከመንፈስ ቅዱስ መወለዱ",
        "status": "approved",
        "reviewed_by": "project owner",
        "reviewed_on": "2026-12-26",
    }
    return Correction.model_validate({**fields, **changes})


def test_an_approved_correction_changes_only_its_own_page() -> None:
    stored = _corpus()
    corrected = CorrectionList(corrections=[_correction()]).apply(stored)
    assert "መወለዱ" in corrected.text("meron:chunk-0001")
    assert corrected.text("meron:chunk-0002") == STORED
    assert corrected.passage(1, "meron:chunk-0001", []).source_filename == "meron.pdf"


def test_the_stored_text_is_never_changed() -> None:
    stored = _corpus()
    CorrectionList(corrections=[_correction()]).apply(stored)
    assert stored.text("meron:chunk-0001") == STORED


def test_a_proposed_correction_changes_nothing() -> None:
    proposed = _correction(status="proposed", reviewed_by=None, reviewed_on=None)
    corrected = CorrectionList(corrections=[proposed]).apply(_corpus())
    assert corrected.text("meron:chunk-0001") == STORED


def test_a_correction_that_is_no_longer_needed_changes_nothing_but_stays_listed() -> None:
    done = _correction(status="no_longer_needed")
    assert CorrectionList(corrections=[done]).apply(_corpus()).text("meron:chunk-0001") == STORED
    assert (done.reviewed_by, done.reviewed_on) == ("project owner", "2026-12-26")


def test_a_correction_cannot_be_approved_without_a_person_and_a_date() -> None:
    with pytest.raises(ValidationError):
        _correction(reviewed_by=None)
    with pytest.raises(ValidationError):
        _correction(reviewed_on=None)


def test_live_answers_use_the_approved_corrections(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "corrections.json"
    path.write_text(
        CorrectionList(corrections=[_correction()]).model_dump_json(), encoding="utf-8"
    )
    monkeypatch.setattr(live, "CORRECTIONS_PATH", path)
    monkeypatch.setattr(live, "_resources", None)
    monkeypatch.setattr(live, "_state", "idle")
    monkeypatch.setattr(live, "open_search", lambda folder: SimpleNamespace(texts=lambda: []))
    monkeypatch.setattr(live.ParentCorpus, "load_many", lambda paths: _corpus())
    corpus = live._loaded_resources().corpus
    assert "መወለዱ" in corpus.text("meron:chunk-0001")


def test_every_listed_correction_matches_the_stored_books() -> None:
    listed = CorrectionList.load(live.CORRECTIONS_PATH).corrections
    assert listed
    for item in listed:
        for path in (
            live.PROCESSED / f"{item.document_id}.chunks.json",
            live.PROCESSED / "books" / item.document_id / "chunks.json",
        ):
            if not path.is_file():
                continue  # large books are rebuilt from the PDF and not in git
            chunks = json.loads(path.read_text(encoding="utf-8"))["chunks"]
            on_page = [c["text"] for c in chunks if c["page_start"] <= item.pdf_page <= c["page_end"]]
            found = any(item.old in text for text in on_page)
            assert found == (item.status != "no_longer_needed"), item
