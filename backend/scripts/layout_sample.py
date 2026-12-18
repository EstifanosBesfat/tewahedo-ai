"""OCR sample pages with column-aware layout and write a review packet.

Reads a book layout file from data/layouts/, OCRs the chosen PDF pages, and
writes, without touching the PDF or any index:

    data/extracted/samples/<document_id>.layout-sample.json
    data/extracted/samples/<document_id>.layout-sample-review.md

It also measures the old reading order on the same OCR words, so the
before/after column mixing is visible.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\layout_sample.py haymanote-abew 2 5 14 21
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import pymupdf  # noqa: E402

from app.ingestion.layout import BookLayout, layout_page  # noqa: E402
from app.ingestion.ocr import ocr_page  # noqa: E402

LAYOUTS = BACKEND_ROOT / "data" / "layouts"
RAW = BACKEND_ROOT / "data" / "raw"
SAMPLES = BACKEND_ROOT / "data" / "extracted" / "samples"


def old_order_mixing(result, gutter: int | None) -> dict[str, int]:
    """How the previous pipeline's line order treats the same page."""

    if gutter is None:
        return {"column_switches": 0, "merged_cross_column_lines": 0}
    lines = sorted(result.lines, key=lambda line: (line.top, line.left))
    sides = [(line.left + line.right) / 2 < gutter for line in lines]
    switches = sum(1 for a, b in zip(sides, sides[1:]) if a != b)
    merged = sum(1 for line in lines if line.left < gutter - 20 and line.right > gutter + 20)
    return {"column_switches": switches, "merged_cross_column_lines": merged}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    document_id = argv[0]
    pages = [int(value) for value in argv[1:]]
    layout_path = LAYOUTS / f"{document_id}.json"
    book = BookLayout.load(layout_path)
    config = json.loads(layout_path.read_text(encoding="utf-8"))
    pdf_path = RAW / config["source_filename"]
    SAMPLES.mkdir(parents=True, exist_ok=True)

    rows = []
    with pymupdf.open(pdf_path) as document:
        for page_number in pages:
            profile = book.profile_for(page_number)
            started = time.perf_counter()
            result = ocr_page(document[page_number - 1])
            seconds = time.perf_counter() - started
            layout = layout_page(result.words, result.image_width, result.image_height, profile)
            new_crossing = sum(
                1
                for column in layout.columns
                for line in column.lines
                if layout.gutter is not None
                and line.left < layout.gutter - 20
                and line.right > layout.gutter + 20
            )
            rows.append(
                {
                    "pdf_page": page_number,
                    "profile": asdict(profile),
                    "ocr_seconds": round(seconds, 1),
                    "mean_confidence": round(result.mean_confidence or 0.0, 2),
                    "image_size": [result.image_width, result.image_height],
                    "gutter": layout.gutter,
                    "header_text": layout.header_text,
                    "printed_page_label": layout.printed_page_label,
                    "printed_page_number": layout.printed_page_number,
                    "flags": list(layout.flags),
                    "dropped_words": list(layout.dropped_words),
                    "old_order": old_order_mixing(result, layout.gutter),
                    "new_lines_crossing_gutter": new_crossing,
                    "columns": [
                        {
                            "index": column.index,
                            "language": column.language,
                            "lines": [asdict(line) for line in column.lines],
                        }
                        for column in layout.columns
                    ],
                }
            )
            print(
                f"page {page_number}: {profile.kind}, gutter {layout.gutter}, "
                f"printed {layout.printed_page_label}, flags {list(layout.flags)}, "
                f"old switches {rows[-1]['old_order']['column_switches']}, "
                f"new crossing {new_crossing}, {seconds:.1f}s"
            )

    out_json = SAMPLES / f"{document_id}.layout-sample.json"
    out_json.write_text(
        json.dumps({"document_id": document_id, "pages": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    out_md = SAMPLES / f"{document_id}.layout-sample-review.md"
    out_md.write_text(review_markdown(config, rows), encoding="utf-8")
    print(f"Wrote {out_json.name} and {out_md.name}")
    return 0


def review_markdown(config: dict, rows: list[dict]) -> str:
    lines = [
        f"# Layout sample review: {config['title']}",
        "",
        f"Source PDF: `data/raw/{config['source_filename']}`. Open each PDF page next to its text "
        "below and check three things:",
        "",
        "1. Each column reads top to bottom and never contains a line from the other column.",
        "2. The language label is right (gez = Ge'ez, amh = Amharic).",
        "3. The printed page number matches the page, or is blank when it is unreadable.",
        "",
        "OCR spelling mistakes are expected here; they are handled later.",
        "",
        "| PDF page | Layout | Printed page | Old order: column switches | New: lines crossing gutter | Flags |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['pdf_page']} | {row['profile']['kind']} | {row['printed_page_label'] or '—'} "
            f"({row['printed_page_number'] or '—'}) | {row['old_order']['column_switches']} | "
            f"{row['new_lines_crossing_gutter']} | {', '.join(row['flags']) or '—'} |"
        )
    for row in rows:
        lines += ["", f"## PDF page {row['pdf_page']} ({row['profile']['kind']})", ""]
        if row["header_text"]:
            lines += [f"Header: {row['header_text']}", ""]
        for column in row["columns"]:
            lines += [f"### Column {column['index'] + 1} ({column['language']})", "", "```text"]
            lines += [line["text"] for line in column["lines"]]
            lines += ["```", ""]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
