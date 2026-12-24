"""Find the whole book part that a list or "how to" question asks about.

A few passages cannot hold a list that runs over many pages, so for these
questions the model also gets the part itself, in reading order.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.answers.passages import ParentCorpus
from app.answers.schemas import SourcePassage

# Measured in docs/superpowers/specs/2026-12-22-whole-section-answers-design.md.
MIN_TITLE_SIMILARITY = 0.70
MAX_SECTION_CHARS = 120_000

_HEADING = re.compile(r"^\W*ክፍል\s+\S+\W*$")
_TITLE_END = re.compile(r"[?።]|:-|--|\.")
_LIST_QUESTION = re.compile(
    r"ምን\s+ምን|እንዴት|የትኞቹ|እነማን|ዘርዝር|ምን\s+ማድረግ|(?:ምን|ምንድን)\s+ናቸው"
)

# Asks for reasons, benefits or results, which a passage often gives several of.
_REASON_QUESTION = re.compile(r"ለምን|ይጠቅማ|ጥቅም|ምክንያት|ያስከትላ|ጉዳት")


@dataclass(frozen=True)
class Section:
    document_id: str
    title: str
    chunk_ids: tuple[str, ...]


def find_sections(corpus: ParentCorpus) -> list[Section]:
    """Parts that start with a line «ክፍል <number>» followed by a title."""

    found: list[tuple[str, str, list[str]]] = []
    for chunk_id in corpus.chunk_ids():
        document_id = str(corpus.record(chunk_id)["document_id"])
        lines = [line.strip() for line in corpus.text(chunk_id).split("\n") if line.strip()]
        for line, following in zip(lines, lines[1:]):
            title = _TITLE_END.split(following, maxsplit=1)[0].strip()
            if _HEADING.match(line) and title:
                found.append((document_id, title, []))
        if found and found[-1][0] == document_id:
            found[-1][2].append(chunk_id)
    return [Section(document_id, title, tuple(ids)) for document_id, title, ids in found]


def is_list_question(question: str) -> bool:
    return _LIST_QUESTION.search(question) is not None


def is_reason_question(question: str) -> bool:
    return _REASON_QUESTION.search(question) is not None


def choose_section(
    question: str,
    passages: Sequence[SourcePassage],
    sections: Sequence[Section],
    embed: Callable[[str], Sequence[float]],
) -> Section | None:
    """The part whose title is closest to the question, if one is close.

    Only parts that hold a retrieved passage are considered. The passage
    ranking does not decide, because an introduction repeats every topic.
    """

    if not is_list_question(question):
        return None
    retrieved = {passage.parent_chunk_id for passage in passages}
    candidates = [section for section in sections if retrieved.intersection(section.chunk_ids)]
    if not candidates:
        return None
    asked = embed(question)
    similarity, best = max(
        ((_cosine(asked, embed(section.title)), section) for section in candidates),
        key=lambda pair: pair[0],
    )
    return best if similarity >= MIN_TITLE_SIMILARITY else None


def section_passages(section: Section, corpus: ParentCorpus) -> list[SourcePassage]:
    """The part in reading order, or nothing when it is too long to send."""

    if sum(len(corpus.text(chunk_id)) for chunk_id in section.chunk_ids) > MAX_SECTION_CHARS:
        return []
    return [
        corpus.passage(rank, chunk_id, [])
        for rank, chunk_id in enumerate(section.chunk_ids, start=1)
    ]


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    return dot / (math.hypot(*left) * math.hypot(*right))
