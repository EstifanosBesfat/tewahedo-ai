"""Pair a parallel book's Ge'ez and Amharic paragraphs and write a review file.

Reads data/extracted/books/<document_id>/pages/*.json (from extract_book.py)
and the book's layout file, then writes:

    data/extracted/books/<document_id>/passages.json      (git-ignored)
    data/extracted/samples/<document_id>.pairing-review.md (small, tracked)

The layout file decides each page's kind and whether it is indexed, so a
range corrected after OCR applies without OCRing again.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\pair_book.py haymanote-abew
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import median

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.ingestion.book_extraction import load_book_pages  # noqa: E402
from app.ingestion.layout import BookLayout  # noqa: E402
from app.ingestion.parallel import pair_book  # noqa: E402
from app.sources.registry import SourceRegistry  # noqa: E402

DATA = BACKEND_ROOT / "data"
REVIEW_PAGES = (15, 22, 30, 41, 150, 300, 450, 560)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    document_id = argv[0]
    record = SourceRegistry.load(DATA / "sources" / "documents.json").get(document_id)
    if record.layout_file is None:
        print(f"{document_id} has no layout file.")
        return 1
    book = BookLayout.load(BACKEND_ROOT / record.layout_file)
    out_dir = DATA / "extracted" / "books" / document_id
    pages = load_book_pages(out_dir)
    for page in pages:
        profile = book.profile_for(page["pdf_page"])
        page["kind"] = profile.kind
        page["index"] = profile.index
    passages = pair_book(document_id, pages)

    aligned = sum(passage["aligned"] for passage in passages)
    body_pages = [p["pdf_page"] for p in pages if p["kind"] == "parallel" and p["index"]]
    started = {passage["pdf_pages"][0] for passage in passages}
    summary = {
        "document_id": document_id,
        "pages_read": len(pages),
        "body_pages": len(body_pages),
        "body_pages_without_a_start": len([n for n in body_pages if n not in started]),
        "passages": len(passages),
        "aligned": aligned,
        "aligned_share": round(aligned / len(passages), 4) if passages else 0.0,
        "median_amharic_chars": median(len(p["amh_text"]) for p in passages) if passages else 0,
        "unaligned_passage_ids": [p["passage_id"] for p in passages if not p["aligned"]],
    }
    (out_dir / "passages.json").write_text(
        json.dumps({"summary": summary, "passages": passages}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )

    lines = [
        f"# Pairing review: {record.title}",
        "",
        f"{summary['passages']} passages from {summary['body_pages']} body pages; "
        f"{summary['aligned']} ({summary['aligned_share']:.1%}) start on the same row in both "
        f"columns. {summary['body_pages_without_a_start']} body pages have no new paragraph "
        "(their text continues the previous passage).",
        "",
        "For each passage below, open the PDF page and check:",
        "",
        "1. The Amharic text is the translation of the Ge'ez text beside it.",
        "2. A passage does not stop in the middle of a paragraph or swallow the next one.",
        "",
        "OCR spelling mistakes and garbled Bible references are expected at this stage.",
        "",
    ]
    for passage in passages:
        if passage["pdf_pages"][0] not in REVIEW_PAGES:
            continue
        lines += [
            f"## {passage['passage_id']} (PDF pages {passage['pdf_pages'][0]}–{passage['pdf_pages'][1]})",
            "",
            f"Section: {passage['section'] or '—'} · Column header: {passage['column_header'] or '—'} · "
            f"Number read: {passage['number_ocr'] or '—'} · Row-aligned: {'yes' if passage['aligned'] else '**no**'}",
            "",
            "Ge'ez:",
            "",
            "```text",
            passage["gez_text"],
            "```",
            "",
            "Amharic:",
            "",
            "```text",
            passage["amh_text"],
            "```",
            "",
        ]
    review = DATA / "extracted" / "samples" / f"{document_id}.pairing-review.md"
    review.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "unaligned_passage_ids"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
