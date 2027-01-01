"""Word corrections that a person approved, laid over the stored book text.

Scanning can turn one word into another and so change a teaching. The stored
text is never edited: ``data/sources/corrections.json`` lists the wrong words,
and only approved ones are replaced when the books are loaded for answers.
Each correction names its PDF page, so the printed page can be checked.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.answers.passages import ParentCorpus


class Correction(BaseModel):
    """``old`` holds enough words around the mistake to be found only there.

    ``no_longer_needed``: the page was read again and the stored text is right now.
    The approval stays on record.
    """

    document_id: str
    pdf_page: int = Field(ge=1)
    old: str = Field(min_length=1)
    new: str = Field(min_length=1)
    status: Literal["proposed", "approved", "rejected", "no_longer_needed"]
    reviewed_by: str | None = None
    reviewed_on: str | None = None
    note: str | None = None

    @model_validator(mode="after")
    def approval_needs_a_person(self) -> "Correction":
        if self.status == "approved" and not (self.reviewed_by and self.reviewed_on):
            raise ValueError("an approved correction needs reviewed_by and reviewed_on")
        return self


class CorrectionList(BaseModel):
    corrections: list[Correction]

    @classmethod
    def load(cls, path: Path) -> "CorrectionList":
        return cls.model_validate_json(path.read_text(encoding="utf-8"))

    def apply(self, corpus: ParentCorpus) -> ParentCorpus:
        """A copy of the corpus with the approved corrections; ``corpus`` stays as it is."""

        approved = [item for item in self.corrections if item.status == "approved"]
        if not approved:
            return corpus
        changed: dict[str, str] = {}
        for chunk_id in corpus.chunk_ids():
            record = corpus.record(chunk_id)
            text = corpus.text(chunk_id)
            for item in approved:
                if (
                    record["document_id"] == item.document_id
                    and int(record["page_start"]) <= item.pdf_page <= int(record["page_end"])
                ):
                    text = text.replace(item.old, item.new)
            if text != corpus.text(chunk_id):
                changed[chunk_id] = text
        return corpus.with_texts(changed)
