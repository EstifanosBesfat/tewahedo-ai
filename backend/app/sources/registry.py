"""The source registry: what each document is, where it came from, and its pages.

Every chunk and citation resolves to one record here. A record pins the PDF
by SHA-256, so a changed or replaced file is detected instead of silently
cited. Printed page numbers come only from human-entered anchors: the anchor
page carries the printed label, and later pages up to the next anchor are
derived by counting. Pages before the first anchor have no printed label.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.ingestion.numerals import ethiopic_number, to_ethiopic_number

LabelStatus = Literal["anchored", "derived", "unknown"]


class SourceInfo(BaseModel):
    channel: str | None = None
    url: str | None = None
    site: str | None = None
    author: str | None = None
    publisher: str | None = None


class PageAnchor(BaseModel):
    pdf_page: int = Field(ge=1)
    printed_label: str = Field(min_length=1)
    style: Literal["ethiopic", "arabic"]

    @property
    def printed_number(self) -> int:
        if self.style == "ethiopic":
            number = ethiopic_number(self.printed_label)
        else:
            number = int(self.printed_label) if self.printed_label.isdigit() else None
        if number is None:
            raise ValueError(f"page anchor label {self.printed_label!r} is not a valid number")
        return number

    @model_validator(mode="after")
    def label_parses(self) -> "PageAnchor":
        self.printed_number  # noqa: B018 - raises on an invalid label
        return self


class DocumentRecord(BaseModel):
    document_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    title: str | None
    title_status: Literal["verified", "working", "unknown"]
    source_filename: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    page_count: int = Field(ge=1)
    authority_category: Literal["website_printout", "book", "teaching_material", "clergy_answers"]
    source: SourceInfo
    layout_file: str | None = None
    page_anchors: list[PageAnchor] = Field(default_factory=list)
    notes: str | None = None

    @model_validator(mode="after")
    def anchors_fit(self) -> "DocumentRecord":
        pages = [anchor.pdf_page for anchor in self.page_anchors]
        if len(set(pages)) != len(pages):
            raise ValueError(f"{self.document_id}: two anchors on the same page")
        if any(page > self.page_count for page in pages):
            raise ValueError(f"{self.document_id}: anchor beyond page {self.page_count}")
        self.page_anchors.sort(key=lambda anchor: anchor.pdf_page)
        return self


@dataclass(frozen=True)
class PageLabel:
    pdf_page: int
    printed_label: str | None
    printed_number: int | None
    status: LabelStatus


class SourceRegistry:
    def __init__(self, documents: list[DocumentRecord]) -> None:
        ids = [document.document_id for document in documents]
        files = [document.source_filename for document in documents]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate document_id in the registry")
        if len(set(files)) != len(files):
            raise ValueError("duplicate source_filename in the registry")
        self._documents = {document.document_id: document for document in documents}

    @classmethod
    def load(cls, path: Path) -> "SourceRegistry":
        data = json.loads(path.read_text(encoding="utf-8"))
        try:
            documents = [DocumentRecord.model_validate(item) for item in data["documents"]]
        except Exception as exc:  # pydantic raises ValidationError, a ValueError
            raise ValueError(str(exc)) from exc
        return cls(documents)

    @property
    def documents(self) -> list[DocumentRecord]:
        return list(self._documents.values())

    def get(self, document_id: str) -> DocumentRecord:
        return self._documents[document_id]

    def page_label(self, document_id: str, pdf_page: int) -> PageLabel:
        document = self._documents[document_id]
        if not 1 <= pdf_page <= document.page_count:
            raise ValueError(f"{document_id} has no PDF page {pdf_page}")
        anchor = None
        for candidate in document.page_anchors:
            if candidate.pdf_page <= pdf_page:
                anchor = candidate
        if anchor is None:
            return PageLabel(pdf_page, None, None, "unknown")
        if anchor.pdf_page == pdf_page:
            return PageLabel(pdf_page, anchor.printed_label, anchor.printed_number, "anchored")
        number = anchor.printed_number + (pdf_page - anchor.pdf_page)
        label = to_ethiopic_number(number) if anchor.style == "ethiopic" else str(number)
        return PageLabel(pdf_page, label, number, "derived")

    def verify_files(self, raw_dir: Path) -> dict[str, str]:
        """Return document ids whose PDF is missing or no longer matches its hash."""

        problems: dict[str, str] = {}
        for document in self._documents.values():
            path = raw_dir / document.source_filename
            if not path.is_file():
                problems[document.document_id] = "file_missing"
                continue
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != document.sha256:
                problems[document.document_id] = "sha256_mismatch"
        return problems
