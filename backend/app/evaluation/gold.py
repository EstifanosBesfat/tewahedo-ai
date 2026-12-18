"""Gold evaluation set v4: one schema for every question set.

Each question records what a correct system does (answer, partial answer,
abstain, or show both sides), the evidence that supports it (document,
parent chunks, PDF pages, and quoted Amharic), and an honest review status.
Only ``verified`` questions may be called ground truth; drafts are kept for
smoke tests until a person reviews them.

Quotes may skip text with «…»: each fragment must appear in the cited text,
in order. Whitespace is ignored because the chunker re-spaces sentence joins.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Category = Literal[
    "direct",
    "paraphrased",
    "conceptual",
    "logical",
    "spelling_variant",
    "geez",
    "partial",
    "conflicting",
    "follow_up",
    "out_of_scope",
]
Behavior = Literal["answer", "partial_answer", "abstain", "show_both"]
ReviewStatus = Literal["verified", "draft_unverified", "rejected"]


def _squeeze(text: str) -> str:
    return "".join(text.split())


def quote_found(quote: str, text: str) -> bool:
    """True when every «…»-separated fragment appears in ``text`` in order."""

    fragments = [_squeeze(part) for part in quote.replace("...", "…").split("…")]
    fragments = [fragment for fragment in fragments if fragment]
    if not fragments:
        return False
    haystack = _squeeze(text)
    position = 0
    for fragment in fragments:
        found = haystack.find(fragment, position)
        if found < 0:
            return False
        position = found + len(fragment)
    return True


class Evidence(BaseModel):
    document_id: str
    chunk_ids: list[str] = Field(default_factory=list)
    pdf_pages: list[int] = Field(default_factory=list)
    quotes: list[str] = Field(default_factory=list)


class Review(BaseModel):
    status: ReviewStatus
    reviewed_by: str | None = None
    reviewed_on: str | None = None
    note: str | None = None

    @model_validator(mode="after")
    def verified_needs_a_reviewer(self) -> "Review":
        if self.status == "verified" and not self.reviewed_by:
            raise ValueError("a verified question needs reviewed_by")
        return self


class Origin(BaseModel):
    set: str
    id: str


class GoldQuestion(BaseModel):
    question_id: str
    question: str = Field(min_length=1)
    language: Literal["am"] = "am"
    category: Category
    answerable: bool
    expected_behavior: Behavior
    expected_answer: str | None = None
    key_facts: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    metric_eligible: bool
    exclusion_reason: str | None = None
    follow_up_of: str | None = None
    review: Review
    origin: Origin

    @model_validator(mode="after")
    def consistent(self) -> "GoldQuestion":
        if self.answerable and self.expected_behavior == "abstain":
            raise ValueError("an answerable question should not expect abstention")
        if not self.answerable and self.expected_behavior not in ("abstain", "partial_answer"):
            raise ValueError("an unanswerable question must abstain or answer partially")
        if self.category == "out_of_scope" and self.answerable:
            raise ValueError("an out-of-scope question is not answerable")
        if self.metric_eligible and not any(e.chunk_ids for e in self.evidence):
            raise ValueError("a metric-eligible question needs evidence chunk ids")
        if self.metric_eligible and not self.answerable:
            raise ValueError("only answerable questions count toward retrieval metrics")
        if self.category == "follow_up" and not self.follow_up_of:
            raise ValueError("a follow-up question must name the question it follows")
        return self


class GoldSet(BaseModel):
    version: str
    notes: str | None = None
    questions: list[GoldQuestion]

    @model_validator(mode="after")
    def unique_ids(self) -> "GoldSet":
        ids = [question.question_id for question in self.questions]
        if len(set(ids)) != len(ids):
            raise ValueError("question ids must be unique")
        return self


def verify_quotes(gold: GoldSet, chunk_texts: Mapping[str, str]) -> dict[str, list[str]]:
    """Quotes not found in their evidence, by question id.

    A quote may sit in one chunk or run across the evidence chunks in the
    order they are listed (a «…» quote can join neighbouring chunks).
    """

    problems: dict[str, list[str]] = {}
    for question in gold.questions:
        for evidence in question.evidence:
            texts = [chunk_texts[c] for c in evidence.chunk_ids if c in chunk_texts]
            joined = "\n".join(texts)
            for quote in evidence.quotes:
                if not any(quote_found(quote, text) for text in [*texts, joined]):
                    problems.setdefault(question.question_id, []).append(quote)
    return problems


def closest_passage(quote: str, text: str) -> tuple[float, str]:
    """The span of ``text`` most like ``quote`` (similarity 0-1, spaced text).

    Windows of whole words around the quote's length are compared with
    whitespace removed; the best one is returned as it reads in the source.
    For locating draft evidence and for review reports, never for verifying.
    """

    from difflib import SequenceMatcher

    target = _squeeze(quote.replace("…", ""))
    words = text.split()
    if not target or not words:
        return 0.0, ""
    size = max(1, len(quote.replace("…", " ").split()))
    best = (0.0, "")
    for width in range(max(1, size - 2), size + 3):
        for start in range(0, max(1, len(words) - width + 1)):
            window = words[start : start + width]
            ratio = SequenceMatcher(None, target, "".join(window), autojunk=False).ratio()
            if ratio > best[0]:
                best = (ratio, " ".join(window))
    return round(best[0], 3), best[1]
