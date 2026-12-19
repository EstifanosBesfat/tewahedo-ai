"""Resumable, layout-aware book extraction with a fake OCR engine."""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf
import pytest

from app.ingestion.book_extraction import extract_book_pages, load_book_pages
from app.ingestion.layout import BookLayout
from app.ingestion.ocr import OcrResult, OcrWord


def make_pdf(path: Path, pages: int) -> None:
    document = pymupdf.open()
    for _ in range(pages):
        document.new_page(width=200, height=300)
    document.save(path)
    document.close()


def fake_result(page_index: int) -> OcrResult:
    words = (
        OcrWord(f"ግዕዝ{page_index}", 90.0, 100, 500, 900, 540, 1, 1, 1),
        OcrWord(f"አማርኛ{page_index}", 90.0, 1100, 500, 1900, 540, 2, 1, 1),
    )
    return OcrResult(
        raw_text="",
        lines=(),
        language="amh",
        dpi=300,
        psm=3,
        preprocessing="test",
        image_width=2000,
        image_height=3000,
        mean_confidence=90.0,
        words=words,
    )


@pytest.fixture()
def book(tmp_path: Path) -> tuple[Path, BookLayout]:
    pdf = tmp_path / "book.pdf"
    make_pdf(pdf, 3)
    layout = tmp_path / "layout.json"
    layout.write_text(
        json.dumps(
            {
                "document_id": "book",
                "title": "ሙከራ",
                "page_ranges": [
                    {"first": 1, "last": 1, "kind": "single", "languages": ["amh"], "index": False},
                    {"first": 2, "last": 3, "kind": "parallel", "languages": ["gez", "amh"]},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return pdf, BookLayout.load(layout)


def test_writes_one_file_per_page_with_columns(tmp_path: Path, book) -> None:
    pdf, layout = book
    calls: list[int] = []

    def ocr(page) -> OcrResult:
        calls.append(page.number + 1)
        return fake_result(page.number + 1)

    out = tmp_path / "out"
    summary = extract_book_pages(pdf, layout, out, ocr=ocr)
    assert calls == [1, 2, 3]
    assert summary["pages_written"] == 3
    page2 = json.loads((out / "pages" / "0002.json").read_text(encoding="utf-8"))
    assert page2["pdf_page"] == 2
    assert page2["kind"] == "parallel"
    assert page2["index"] is True
    assert [c["language"] for c in page2["columns"]] == ["gez", "amh"]
    assert page2["columns"][0]["lines"][0]["text"] == "ግዕዝ2"
    assert page2["columns"][0]["lines"][0]["box"] == [100, 500, 900, 540]
    page1 = json.loads((out / "pages" / "0001.json").read_text(encoding="utf-8"))
    assert page1["index"] is False


def test_resumes_without_redoing_finished_pages(tmp_path: Path, book) -> None:
    pdf, layout = book
    out = tmp_path / "out"
    extract_book_pages(pdf, layout, out, ocr=lambda page: fake_result(page.number + 1), last=2)
    calls: list[int] = []

    def ocr(page) -> OcrResult:
        calls.append(page.number + 1)
        return fake_result(page.number + 1)

    summary = extract_book_pages(pdf, layout, out, ocr=ocr)
    assert calls == [3]
    assert summary["pages_skipped"] == 2
    pages = load_book_pages(out)
    assert [page["pdf_page"] for page in pages] == [1, 2, 3]


def test_a_failing_page_is_recorded_and_the_rest_continue(tmp_path: Path, book) -> None:
    pdf, layout = book

    def ocr(page) -> OcrResult:
        if page.number == 1:
            raise RuntimeError("tesseract crashed")
        return fake_result(page.number + 1)

    out = tmp_path / "out"
    summary = extract_book_pages(pdf, layout, out, ocr=ocr)
    assert summary["failed_pages"] == {2: "RuntimeError"}
    assert not (out / "pages" / "0002.json").exists()
    assert (out / "pages" / "0003.json").exists()


def test_workers_give_the_same_pages_as_one_at_a_time(tmp_path: Path, book) -> None:
    pdf, layout = book
    ocr = lambda page: fake_result(page.number + 1)  # noqa: E731
    extract_book_pages(pdf, layout, tmp_path / "one", ocr=ocr)
    summary = extract_book_pages(pdf, layout, tmp_path / "three", ocr=ocr, workers=3)
    assert summary["pages_written"] == 3

    def without_time(pages: list[dict]) -> list[dict]:
        return [{**page, "ocr": {**page["ocr"], "seconds": 0}} for page in pages]

    assert without_time(load_book_pages(tmp_path / "one")) == without_time(load_book_pages(tmp_path / "three"))
