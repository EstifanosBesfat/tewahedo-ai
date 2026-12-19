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
from typing import Literal, get_args

from app.ingestion.numerals import ethiopic_number
from app.ingestion.ocr import OcrWord

__all__ = [
    "BookLayout",
    "LayoutColumn",
    "LayoutLine",
    "PageLayout",
    "PageProfile",
    "ethiopic_number",
    "find_gutter",
    "layout_page",
]

LayoutKind = Literal["single", "two_column", "parallel", "spread", "page"]

GUTTER_MIN_CONFIDENCE = 30.0
BODY_MIN_CONFIDENCE = 10.0
HEADER_BAND = 0.13
FOOTER_BAND = 0.16
DEBRIS_LINE_LETTERS = 8
NOISE_CONFIDENCE = 45.0
NOISE_LETTERS = 6
PAGE_NUMBER_CONFIDENCE = 70.0
FOLD_MARGIN = 0.03
MAX_FOLD_CROSSINGS = 0.10
PAGE_NUMBER_EDGE = 0.20
CENTRAL_BAND = 0.30
GUTTER_SEARCH = (0.30, 0.70)
GUTTER_BIN = 10

_NUMBER_LIKE_RE = re.compile(r"^[፩-፼0-9]+$")
_ETHIOPIC_LETTER_RE = re.compile(r"[\u1200-\u135A]")
# A fold shadow reads as «|», «1.», «]»: only ASCII marks and digits.
_FOLD_DEBRIS_RE = re.compile(r"[\x21-\x40\x5b-\x60\x7b-\x7e–—]+")
_LATIN_LETTER_RE = re.compile(r"[A-Za-z]")
_PUNCTUATION = "፡።፣፤፥፦፧፨.,:;|!?'\"«»()[]-"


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
    words: tuple[OcrWord, ...] = ()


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


def estimate_fold(words: Sequence[OcrWord], image_width: int) -> int | None:
    """Where the two book pages of a spread meet.

    The clean gutter when there is one; otherwise the least crossed place near
    the middle, for scans where OCR already ran across the fold.
    """

    gutter = find_gutter(words, image_width)
    if gutter is not None:
        return gutter
    confident = [w for w in words if w.confidence >= GUTTER_MIN_CONFIDENCE]
    if not confident:
        return None
    candidates = range(int(image_width * 0.40), int(image_width * 0.60), GUTTER_BIN)
    crossings = {x: sum(w.left <= x <= w.right for w in confident) for x in candidates}
    least = min(crossings.values())
    best = [x for x, count in crossings.items() if count == least]
    return best[len(best) // 2]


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
                words=tuple(members),
            )
        )
    return tuple(sorted(lines, key=lambda line: (line.top, line.left)))


def _book_page_lines(
    words: Sequence[OcrWord], image_height: int
) -> tuple[tuple[LayoutLine, ...], list[str]]:
    """Lines of one book page without page numbers, site stamps and debris."""

    kept: list[OcrWord] = []
    dropped: list[str] = []
    for line in _lines(words):
        in_margin = (
            line.top < image_height * HEADER_BAND
            or line.bottom > image_height * (1 - FOOTER_BAND)
        )
        letters = len(_ETHIOPIC_LETTER_RE.findall(line.text))
        # Decorative rules and page numbers come out as a few doubtful letters.
        noise = line.confidence < NOISE_CONFIDENCE and (in_margin or letters <= NOISE_LETTERS)
        misread_number = in_margin and letters <= 2 and line.confidence < PAGE_NUMBER_CONFIDENCE
        if noise or misread_number or (in_margin and letters == 0):
            dropped += [w.text for w in line.words]
            continue
        for w in line.words:
            is_latin = _LATIN_LETTER_RE.search(w.text) and not _ETHIOPIC_LETTER_RE.search(w.text)
            if is_latin and letters >= DEBRIS_LINE_LETTERS:
                dropped.append(w.text)
            else:
                kept.append(w)
    return _lines(kept), dropped


def _layout_whole_pages(
    words: Sequence[OcrWord],
    image_width: int,
    image_height: int,
    profile: PageProfile,
) -> PageLayout:
    """One full page (``page``), or two book pages in one scan (``spread``).

    Unlike ``two_column``, each half of a spread is a page of its own: text
    near the fold is body text, and each half has its own page number.
    """

    readable = [w for w in words if w.confidence >= BODY_MIN_CONFIDENCE]
    dropped = [w.text for w in words if w.confidence < BODY_MIN_CONFIDENCE]
    flags: list[str] = []
    gutter = None
    halves = [readable]
    if profile.kind == "spread":
        low, high = image_height * HEADER_BAND, image_height * (1 - FOOTER_BAND)
        body = [
            w
            for w in readable
            if (w.top >= low and w.bottom <= high) or _ETHIOPIC_LETTER_RE.search(w.text)
        ]
        gutter = estimate_fold(body, image_width)
        crossing = sum(gutter is not None and w.left < gutter < w.right for w in body)
        if gutter is None or crossing > max(2, len(body) * MAX_FOLD_CROSSINGS):
            gutter = None
            flags.append("gutter_not_found")
        else:
            near = image_width * FOLD_MARGIN
            debris = [
                w
                for w in readable
                if _FOLD_DEBRIS_RE.fullmatch(w.text) and w.right > gutter - near and w.left < gutter + near
            ]
            dropped += [w.text for w in debris]
            readable = [w for w in readable if w not in debris]
            halves = [
                [w for w in readable if (w.left + w.right) / 2 < gutter],
                [w for w in readable if (w.left + w.right) / 2 >= gutter],
            ]
    columns = []
    for index, half in enumerate(halves):
        lines, removed = _book_page_lines(half, image_height)
        dropped += removed
        columns.append(LayoutColumn(index, profile.languages[0], lines))
    return PageLayout(
        kind=profile.kind,
        gutter=gutter,
        columns=tuple(columns),
        header_text="",
        printed_page_label=None,
        printed_page_number=None,
        dropped_words=tuple(dropped),
        flags=tuple(flags),
    )


def layout_page(
    words: Sequence[OcrWord],
    image_width: int,
    image_height: int,
    profile: PageProfile,
) -> PageLayout:
    if profile.kind in ("spread", "page"):
        return _layout_whole_pages(words, image_width, image_height, profile)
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
            if kind not in get_args(LayoutKind):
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
