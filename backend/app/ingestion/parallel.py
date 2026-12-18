"""Pair Ge'ez paragraphs with their Amharic translation on parallel pages.

In a parallel book each Ge'ez paragraph and its Amharic translation start on
the same row. Paragraph numbers are often unreadable after OCR, so pairing
uses position, not numbers:

1. A Ge'ez paragraph starts on a line set out to the left of the body text.
2. Both columns are cut at the heights of those starts.
3. A cut counts as aligned only when an Amharic line also starts within
   ``ROW_TOLERANCE`` pixels; otherwise the passage is flagged, not guessed.

Section headings («ምዕራፍ …», «ክፍል …») and the header at the top of each column
become context, not passage text. Text above the first start on a page
continues the previous page's last passage. Short, low-confidence fragments
(usually garbled margin numbers) are dropped and listed with the passage.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

ROW_TOLERANCE = 40
OUTDENT = 25
CENTERED_OFFSET = 100
NOISE_CONFIDENCE = 45.0
NOISE_LENGTH = 6
LOCAL_WINDOW = 300
_HEADING_RE = re.compile(r"^(?:ም[ዕፅ]\s*ራፍ|ክፍል)")
_JUNK_PREFIX_RE = re.compile(r"^[\s.\-:|'\"‹›«»_=~`,;]+")
# A numbered paragraph opens with a short token (the number, often misread)
# followed by a separator: «፲፪፤», «8 ፤», «ፄ፥».
_START_RE = re.compile(r"^([^\s፡።፣፤፥፦]{1,4})\s*[፤፥፣:;]")
_NUMERAL_START_RE = re.compile(r"^([\u1369-\u137C][\u1369-\u137C0-9]{0,3})(?=\s|$)")
_SEPARATOR_START_RE = re.compile(r"^[፤፥፣]")
_LETTER_RE = re.compile(r"[\u1200-\u135A]")
_STRIP = "፡።፣፤፥፦፧፨.,:;|!?'\"«»()[]-* "


def _is_noise(line: dict) -> bool:
    text = line["text"].strip()
    if len(text) > NOISE_LENGTH:
        return False
    return float(line["confidence"]) < NOISE_CONFIDENCE or not _LETTER_RE.search(text)


def _start_number(text: str) -> str | None:
    """The paragraph-number token if the line opens like a numbered paragraph."""

    cleaned = _JUNK_PREFIX_RE.sub("", text)
    for pattern in (_START_RE, _NUMERAL_START_RE):
        match = pattern.match(cleaned)
        if match:
            return match.group(1)
    if _SEPARATOR_START_RE.match(cleaned):
        return ""
    return None


def _left(line: dict) -> int:
    return int(line["box"][0])


def _top(line: dict) -> int:
    return int(line["box"][1])


def _body_left(lines: Sequence[dict]) -> int:
    """The left edge where most lines begin.

    Body lines outnumber paragraph starts, headings and the column header, so
    the most common left position (in 40 px buckets; ties go to the rightmost
    bucket, since starts are set out to the left) is the body margin.
    """

    lefts = [_left(line) for line in lines]
    if not lefts:
        return 0
    buckets: dict[int, list[int]] = {}
    for left in lefts:
        buckets.setdefault(left // 40, []).append(left)
    best = max(buckets, key=lambda key: (len(buckets[key]), key))
    members = sorted(buckets[best])
    return members[len(members) // 2]


def _local_body_left(line: dict, lines: Sequence[dict]) -> int:
    """Body margin near this line; scans are often tilted."""

    near = [other for other in lines if abs(_top(other) - _top(line)) <= LOCAL_WINDOW]
    return _body_left(near if len(near) >= 3 else lines)


def _classify(lines: Sequence[dict]) -> dict[str, Any]:
    """Split one column into noise, header, headings, starts and body lines."""

    ordered = sorted(lines, key=_top)
    noise = [line for line in ordered if _is_noise(line)]
    content = [line for line in ordered if not _is_noise(line)]
    if not content:
        return {"noise": noise, "header": None, "headings": [], "text": [], "starts": [], "body_left": 0}
    extent = max(int(line["box"][2]) for line in content) - min(_left(line) for line in content)
    body_left = _body_left(content)

    header = None
    headings: list[dict] = []
    text: list[dict] = []
    for position, line in enumerate(content):
        width = int(line["box"][2]) - _left(line)
        centered = _left(line) >= body_left + CENTERED_OFFSET and width < extent * 0.6
        if centered and _HEADING_RE.match(line["text"].strip(_STRIP)):
            headings.append(line)
        elif centered and position == 0:
            header = line
        else:
            text.append(line)
    starts = [
        line
        for line in text
        if _start_number(line["text"]) is not None
        and _left(line) <= _local_body_left(line, text) - OUTDENT
    ]
    return {
        "noise": noise,
        "header": header,
        "headings": headings,
        "text": text,
        "starts": starts,
        "body_left": body_left,
    }


def _box(page: int, line: dict) -> dict[str, Any]:
    return {"pdf_page": page, "box": [int(value) for value in line["box"]]}


def _new_passage(document_id: str, page: int, number: int, section: str | None, header: str | None) -> dict:
    return {
        "passage_id": f"{document_id}:p{page:04d}-{number:02d}",
        "document_id": document_id,
        "pdf_pages": [page, page],
        "section": section,
        "column_header": header,
        "number_ocr": None,
        "aligned": True,
        "gez_lines": [],
        "amh_lines": [],
        "amh_confidences": [],
        "gez_boxes": [],
        "amh_boxes": [],
        "dropped_lines": [],
    }


def pair_book(document_id: str, pages: Sequence[dict]) -> list[dict]:
    passages: list[dict] = []
    section: str | None = None
    for page in sorted(pages, key=lambda item: item["pdf_page"]):
        if page.get("kind") != "parallel" or not page.get("index", True):
            continue
        number = int(page["pdf_page"])
        by_language = {column["language"]: column["lines"] for column in page["columns"]}
        if "gez" not in by_language or "amh" not in by_language:
            continue
        gez = _classify(by_language["gez"])
        amh = _classify(by_language["amh"])
        header_line = gez["header"] or amh["header"]
        header = header_line["text"] if header_line else None

        heading_rows = sorted(gez["headings"] + amh["headings"], key=_top)
        starts = gez["starts"]
        start_tops = [_top(line) for line in starts]

        def segment(top: int, tolerance: int) -> int:
            index = -1
            for position, start in enumerate(start_tops):
                if start - tolerance <= top:
                    index = position
            return index

        def section_at(top: int) -> str | None:
            current = section
            for heading in heading_rows:
                if _top(heading) <= top + ROW_TOLERANCE:
                    current = heading["text"]
            return current

        page_passages = []
        for position, start in enumerate(starts, start=1):
            passage = _new_passage(document_id, number, position, section_at(_top(start)), header)
            passage["number_ocr"] = _start_number(start["text"]) or None
            amh_tops = [_top(line) for line in amh["text"]]
            passage["aligned"] = any(abs(top - _top(start)) <= ROW_TOLERANCE for top in amh_tops)
            page_passages.append(passage)
        if heading_rows:
            section = heading_rows[-1]["text"]

        def target(index: int) -> dict | None:
            if index >= 0:
                return page_passages[index]
            if passages:
                passages[-1]["pdf_pages"][1] = number
                return passages[-1]
            orphan = _new_passage(document_id, number, 0, section, header)
            orphan["aligned"] = False
            passages.append(orphan)
            return orphan

        for line in gez["text"]:
            passage = target(segment(_top(line), 0))
            passage["gez_lines"].append(line["text"])
            passage["gez_boxes"].append(_box(number, line))
        for line in amh["text"]:
            passage = target(segment(_top(line), ROW_TOLERANCE))
            passage["amh_lines"].append(line["text"])
            passage["amh_confidences"].append(float(line["confidence"]))
            passage["amh_boxes"].append(_box(number, line))
        for line in gez["noise"] + amh["noise"]:
            tolerance = 0 if line in gez["noise"] else ROW_TOLERANCE
            target(segment(_top(line), tolerance))["dropped_lines"].append(line["text"])
        passages.extend(page_passages)

    for passage in passages:
        passage["gez_text"] = "\n".join(passage.pop("gez_lines"))
        passage["amh_text"] = "\n".join(passage.pop("amh_lines"))
        confidences = passage.pop("amh_confidences")
        passage["amh_confidence"] = (
            round(sum(confidences) / len(confidences), 2) if confidences else None
        )
    return passages
