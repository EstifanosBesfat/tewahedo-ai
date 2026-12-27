"""List questions get the whole book part they ask about."""

from __future__ import annotations

import pytest

from app.answers.passages import ParentCorpus
from app.answers import sections as parts
from app.answers.sections import find_sections, is_list_question

TEXTS = [
    "መግቢያ",
    "የመግቢያው መጨረሻ\n\nክፍል ሁለት\n\nለንስሐ የሚያበረታቱ ሁኔታዎች\n\n1. ማንነትህን",
    "በዚህ ክፍል ሁለት ነገር አለ",
    "ክፍል ሦስት\n\nእንዴት ንስሐ ይገባል?- ወደ ንስሐ በሚወስደው የሕይወት ጐዳና",
    "፪. ምክንያትን ማስወገድ",
]


@pytest.fixture()
def corpus() -> ParentCorpus:
    chunks = [
        {
            "chunk_id": f"book:chunk-{number:04d}",
            "document_id": "book",
            "page_start": number,
            "page_end": number,
            "text": text,
            "extraction_method": "ocr",
            "source_quality_score": 90,
        }
        for number, text in enumerate(TEXTS, start=1)
    ]
    return ParentCorpus({"document_id": "book", "source_filename": "b.pdf", "chunks": chunks})


def embed(text: str) -> list[float]:
    if "እንዴት" in text or "ዝግጅቶች" in text:
        return [1.0, 0.0]
    return [0.6, 0.8] if "የሚያበረታቱ" in text else [0.0, 1.0]


def choose_section(question, passages, sections, embed):
    return parts.choose_section(question, passages, sections, embed(question), embed, 0.70)


def passages(corpus: ParentCorpus, *numbers: int):
    return [corpus.passage(i, f"book:chunk-{n:04d}", []) for i, n in enumerate(numbers, start=1)]


def test_parts_run_from_heading_to_next_heading(corpus: ParentCorpus) -> None:
    sections = find_sections(corpus)
    assert [(s.title, [i[-1] for i in s.chunk_ids]) for s in sections] == [
        ("ለንስሐ የሚያበረታቱ ሁኔታዎች", ["2", "3"]),
        ("እንዴት ንስሐ ይገባል", ["4", "5"]),
    ]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("ንስሐ ለመግባት የሚያስፈልጉ ቅድመ ዝግጅቶች ምን ምን ናቸው?", True),
        ("እንዴት ንስሐ ልግባ?", True),
        ("ንስሐ ለመግባት ምን ማድረግ አለብኝ?", True),
        ("ሰባቱ የጸሎት ጊዜያት የትኞቹ ናቸው?", True),
        ("ንስሐ ማለት ምን ማለት ነው?", False),
        ("ሜሮን ምንድን ነዉ?", False),
    ],
)
def test_list_questions(question: str, expected: bool) -> None:
    assert is_list_question(question) is expected


def test_the_title_decides_not_the_best_passage(corpus: ParentCorpus) -> None:
    chosen = choose_section("ቅድመ ዝግጅቶች ምን ምን ናቸው?", passages(corpus, 2, 5), find_sections(corpus), embed)
    assert chosen is not None and chosen.title == "እንዴት ንስሐ ይገባል"


def test_no_part_is_sent_without_a_good_reason(corpus: ParentCorpus) -> None:
    sections = find_sections(corpus)
    question = "ቅድመ ዝግጅቶች ምን ምን ናቸው?"
    assert choose_section("ንስሐ ማለት ምን ማለት ነው?", passages(corpus, 4), sections, embed) is None
    assert choose_section(question, passages(corpus, 1), sections, embed) is None
    assert choose_section(question, passages(corpus, 2), sections, embed) is None
