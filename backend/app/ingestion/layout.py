"""Column-aware reading order for scanned pages, from OCR word boxes.

Tesseract's own line order runs straight across a page, so on a two-column
page the left and right columns interleave. Here every word is assigned to a
column by the empty vertical gap (gutter) between the columns, and lines are
rebuilt inside each column. The running header and the printed page number
are kept apart from the body. Nothing is guessed: a page number is recorded
only when it reads as a valid Ethiopic numeral, and a column page whose
gutter cannot be found is flagged instead of silently mixed.

Which pages are single, two-column, or parallel (Ge'ez left, Amharic right)
comes from a per-book layout file, not from guessing the language.
"""

from __future__ import annotations

import json
import re
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.ingestion.ocr import OcrWord

LayoutKind = Literal["single", "two_column", "parallel"]

GUTTER_MIN_CONFIDENCE = 30.0
BODY_MIN_CONFIDENCE = 10.0
HEADER_BAND = 0.13
PAGE_NUMBER_EDGE = 0.20
CENTRAL_BAND = 0.30
GUTTER_SEARCH = (0.30, 0.70)
GUTTER_BIN = 10

_ETHIOPIC_NUMBER_RE = re.compile(
    r"^(?:(?P<hundreds_tens>[፲-፺])?(?P<hundreds_ones>[፩-፱])?(?P<hundred>፻))?"
    r"(?P<tens>[፲-፺])?(?P<ones>[፩-፱])?$"
)
_NUMBER_LIKE_RE = re.compile(r"^[፩-፼0-9]+$")
_PUNCTUATION = "፡።፣፤፥፦፧፨.,:;|!?'\"«»()[]-"


def ethiopic_number(label: str) -> int | None:
    """Parse an Ethiopic numeral below 10,000, or return None.

    Mixed scripts (``፻2``), Arabic digits, and malformed sequences such as
    ``፳፳`` are rejected rather than repaired.
    """

    if not label:
        return None
    match = _ETHIOPIC_NUMBER_RE.fullmatch(label)
    if match is None:
        return None
    value = 0
    if match.group("hundred"):
        multiplier = 0
        if match.group("hundreds_tens"):
            multiplier += (ord(match.group("hundreds_tens")) - 0x1371) * 10
        if match.group("hundreds_ones"):
            multiplier += ord(match.group("hundreds_ones")) - 0x1368
        value += (multiplier or 1) * 100
    if match.group("tens"):
        value += (ord(match.group("tens")) - 0x1371) * 10
    if match.group("ones"):
        value += ord(match.group("ones")) - 0x1368
    return value or None


@dataclass(frozen=True)
class PageProfile:
    kind: LayoutKind
    languages: tuple[str, ...]
    index: bool = True


@dataclass(frozen=True)
class LayoutLine:
    text: str
    confidence: float
    left: int
    top: int
    right: int
    bottom: int


@dataclass(frozen=True)
class LayoutColumn:
    index: int
    language: str
    lines: tuple[LayoutLine, ...]

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


@dataclass(frozen=True)
class PageLayout:
    kind: LayoutKind
    gutter: int | None
    columns: tuple[LayoutColumn, ...]
    header_text: str
    printed_page_label: str | None
    printed_page_number: int | None
    dropped_words: tuple[str, ...]
    flags: tuple[str, ...]

    @property
    def text(self) -> str:
        """Columns in reading order, separated by a blank line."""

        return "\n\n".join(column.text for column in self.columns if column.text)


def find_gutter(words: Sequence[OcrWord], image_width: int) -> int | None:
    """Return the x of the empty band between two columns, or None.

    Only confident words are counted. A band in the middle 40% of the page
    qualifies when at most max(2, 2%) of the words cross it, which tolerates
    a running header or one word that spills over.
    """

    confident = [w for w in words if w.confidence >= GUTTER_MIN_CONFIDENCE]
    if not confident or image_width <= 0:
        return None
    bins = [0] * (image_width // GUTTER_BIN + 1)
    for w in confident:
        for b in range(max(0, w.left) // GUTTER_BIN, min(image_width, w.right) // GUTTER_BIN + 1):
            if b < len(bins):
                bins[b] += 1
    low = int(image_width * GUTTER_SEARCH[0]) // GUTTER_BIN
    high = int(image_width * GUTTER_SEARCH[1]) // GUTTER_BIN
    segment = bins[low:high]
    if not segment:
        return None
    lowest = min(segment)
    if lowest > max(2, len(confident) * 0.02):
        return None
    best_start, best_length, start = 0, 0, None
    for offset, count in enumerate([*segment, lowest + 1]):
        if count == lowest and start is None:
            start = offset
        elif count != lowest and start is not None:
            if offset - start > best_length:
                best_start, best_length = start, offset - start
            start = None
    center_bin = low + best_start + best_length / 2
    return int(center_bin * GUTTER_BIN)


def _strip_punctuation(text: str) -> str:
    return text.strip(_PUNCTUATION + " ")


def _lines(words: Sequence[OcrWord]) -> tuple[LayoutLine, ...]:
    grouped: dict[tuple[int, int, int], list[OcrWord]] = {}
    for w in words:
        grouped.setdefault((w.block, w.paragraph, w.line), []).append(w)
    lines = []
    for members in grouped.values():
        members.sort(key=lambda w: w.left)
        lines.append(
            LayoutLine(
                text=" ".join(w.text for w in members),
                confidence=round(statistics.fmean(w.confidence for w in members), 2),
                left=min(w.left for w in members),
                top=min(w.top for w in members),
                right=max(w.right for w in members),
                bottom=max(w.bottom for w in members),
            )
        )
    return tuple(sorted(lines, key=lambda line: (line.top, line.left)))


def layout_page(
    words: Sequence[OcrWord],
    image_width: int,
    image_height: int,
    profile: PageProfile,
) -> PageLayout:
    flags: list[str] = []
    dropped: list[str] = []
    header: list[OcrWord] = []
    number_candidates: list[OcrWord] = []
    body: list[OcrWord] = []

    central_low = image_width * (0.5 - CENTRAL_BAND / 2)
    central_high = image_width * (0.5 + CENTRAL_BAND / 2)
    for w in words:
        if w.confidence < BODY_MIN_CONFIDENCE:
            dropped.append(w.text)
            continue
        if w.top < image_height * HEADER_BAND:
            center = (w.left + w.right) / 2
            at_edge = (
                center < image_width * PAGE_NUMBER_EDGE
                or center > image_width * (1 - PAGE_NUMBER_EDGE)
            )
            if at_edge and _NUMBER_LIKE_RE.fullmatch(_strip_punctuation(w.text) or "-"):
                number_candidates.append(w)
                continue
            if central_low <= center <= central_high:
                header.append(w)
                continue
        body.append(w)

    label = None
    number = None
    for candidate in number_candidates:
        cleaned = _strip_punctuation(candidate.text)
        parsed = ethiopic_number(cleaned)
        if parsed is not None:
            label, number = cleaned, parsed
            break
    if number_candidates and label is None:
        flags.append("unreadable_page_number")

    gutter = None
    if profile.kind == "single":
        columns = (LayoutColumn(0, profile.languages[0], _lines(body)),)
    else:
        gutter = find_gutter(body, image_width)
        if gutter is None:
            flags.append("gutter_not_found")
            columns = (LayoutColumn(0, "unknown", _lines(body)),)
        else:
            left = [w for w in body if (w.left + w.right) / 2 < gutter]
            right = [w for w in body if (w.left + w.right) / 2 >= gutter]
            if profile.kind == "parallel":
                languages = (profile.languages[0], profile.languages[1])
            else:
                languages = (profile.languages[0], profile.languages[0])
            columns = (
                LayoutColumn(0, languages[0], _lines(left)),
                LayoutColumn(1, languages[1], _lines(right)),
            )

    header_line = " ".join(w.text for w in sorted(header, key=lambda w: (w.top // 40, w.left)))
    return PageLayout(
        kind=profile.kind,
        gutter=gutter,
        columns=columns,
        header_text=header_line,
        printed_page_label=label,
        printed_page_number=number,
        dropped_words=tuple(dropped),
        flags=tuple(flags),
    )


@dataclass(frozen=True)
class PageRange:
    first: int
    last: int
    profile: PageProfile


@dataclass(frozen=True)
class BookLayout:
    """Per-book page ranges, each with a layout kind and column languages."""

    document_id: str
    title: str
    ranges: tuple[PageRange, ...]

    @classmethod
    def load(cls, path: Path) -> "BookLayout":
        data = json.loads(path.read_text(encoding="utf-8"))
        ranges = []
        for item in data["page_ranges"]:
            kind = item["kind"]
            languages = tuple(item["languages"])
            if kind not in ("single", "two_column", "parallel"):
                raise ValueError(f"unknown layout kind {kind}")
            if kind == "parallel" and len(languages) != 2:
                raise ValueError("a parallel range needs two languages")
            if not languages:
                raise ValueError("every range needs a language")
            first, last = int(item["first"]), int(item["last"])
            if first < 1 or last < first:
                raise ValueError(f"invalid page range {first}-{last}")
            ranges.append(
                PageRange(first, last, PageProfile(kind, languages, bool(item.get("index", True))))
            )
        ranges.sort(key=lambda r: r.first)
        for earlier, later in zip(ranges, ranges[1:]):
            if later.first <= earlier.last:
                raise ValueError(f"page ranges overlap at page {later.first}")
        return cls(str(data["document_id"]), str(data["title"]), tuple(ranges))

    def profile_for(self, page_number: int) -> PageProfile:
        for page_range in self.ranges:
            if page_range.first <= page_number <= page_range.last:
                return page_range.profile
        raise ValueError(f"page {page_number} has no layout range")
