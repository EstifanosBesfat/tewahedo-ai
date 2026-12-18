"""Source registry: document metadata, file hashes, and printed page labels."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from app.ingestion.numerals import ethiopic_number, to_ethiopic_number
from app.sources.registry import SourceRegistry


def record(**overrides) -> dict:
    base = {
        "document_id": "book",
        "title": "ሃይማኖተ አበው",
        "title_status": "verified",
        "source_filename": "book.pdf",
        "sha256": "0" * 64,
        "page_count": 100,
        "authority_category": "book",
        "source": {"channel": "Telegram"},
        "page_anchors": [],
    }
    base.update(overrides)
    return base


def write(tmp_path: Path, *documents: dict) -> Path:
    path = tmp_path / "documents.json"
    path.write_text(
        json.dumps({"documents": list(documents)}, ensure_ascii=False), encoding="utf-8"
    )
    return path


@pytest.mark.parametrize("value", [1, 9, 10, 27, 99, 100, 102, 120, 234, 598, 999, 1000])
def test_ethiopic_numbers_round_trip(value: int) -> None:
    assert ethiopic_number(to_ethiopic_number(value)) == value


def test_known_ethiopic_spellings() -> None:
    assert to_ethiopic_number(27) == "፳፯"
    assert to_ethiopic_number(100) == "፻"
    assert to_ethiopic_number(234) == "፪፻፴፬"


def test_page_labels_derive_from_the_nearest_earlier_anchor(tmp_path: Path) -> None:
    registry = SourceRegistry.load(
        write(
            tmp_path,
            record(
                page_count=400,
                page_anchors=[
                    {"pdf_page": 21, "printed_label": "፳፯", "style": "ethiopic"},
                    {"pdf_page": 300, "printed_label": "፩", "style": "ethiopic"},
                ]
            ),
        )
    )
    anchored = registry.page_label("book", 21)
    assert (anchored.printed_number, anchored.printed_label, anchored.status) == (27, "፳፯", "anchored")
    derived = registry.page_label("book", 25)
    assert (derived.printed_number, derived.printed_label, derived.status) == (31, "፴፩", "derived")
    restarted = registry.page_label("book", 302)
    assert (restarted.printed_number, restarted.status) == (3, "derived")


def test_pages_before_any_anchor_have_no_label(tmp_path: Path) -> None:
    registry = SourceRegistry.load(
        write(tmp_path, record(page_anchors=[{"pdf_page": 21, "printed_label": "፳፯", "style": "ethiopic"}]))
    )
    label = registry.page_label("book", 5)
    assert (label.printed_label, label.printed_number, label.status) == (None, None, "unknown")


def test_page_label_outside_the_document_is_an_error(tmp_path: Path) -> None:
    registry = SourceRegistry.load(write(tmp_path, record()))
    with pytest.raises(ValueError):
        registry.page_label("book", 101)
    with pytest.raises(KeyError):
        registry.page_label("other", 1)


@pytest.mark.parametrize(
    "bad",
    [
        {"document_id": "Has Spaces"},
        {"sha256": "abc"},
        {"page_anchors": [{"pdf_page": 101, "printed_label": "፩", "style": "ethiopic"}]},
        {"page_anchors": [{"pdf_page": 5, "printed_label": "፻2", "style": "ethiopic"}]},
        {"page_anchors": [{"pdf_page": 5, "printed_label": "x", "style": "arabic"}]},
        {
            "page_anchors": [
                {"pdf_page": 5, "printed_label": "፩", "style": "ethiopic"},
                {"pdf_page": 5, "printed_label": "፪", "style": "ethiopic"},
            ]
        },
    ],
)
def test_invalid_records_are_rejected(tmp_path: Path, bad: dict) -> None:
    with pytest.raises(ValueError):
        SourceRegistry.load(write(tmp_path, record(**bad)))


def test_duplicate_documents_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        SourceRegistry.load(write(tmp_path, record(), record(source_filename="other.pdf")))


def test_verify_files_reports_missing_and_changed_pdfs(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "good.pdf").write_bytes(b"good")
    (raw / "changed.pdf").write_bytes(b"new bytes")
    good_hash = hashlib.sha256(b"good").hexdigest()
    registry = SourceRegistry.load(
        write(
            tmp_path,
            record(document_id="good", source_filename="good.pdf", sha256=good_hash),
            record(document_id="changed", source_filename="changed.pdf", sha256=good_hash),
            record(document_id="missing", source_filename="missing.pdf"),
        )
    )
    problems = registry.verify_files(raw)
    assert problems == {"changed": "sha256_mismatch", "missing": "file_missing"}
