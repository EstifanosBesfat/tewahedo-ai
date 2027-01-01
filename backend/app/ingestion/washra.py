"""Exact text of pages typed in the old Washra fonts.

Older Amharic PDFs hold typed letters, but under signs that other programs
read as nonsense. Each sign stands for one letter, so a table gives the exact
text and no OCR has to guess. The table was made from ህላዌ እግዚአብሔር and
ምስጢረ ሜሮን and every sign was compared with its printed shape. See
``data/evaluation/reading-check-halewotegziabher-2027-01-01-report.md``.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass

import pymupdf

from app.ingestion.ocr import OCR_DPI, OCR_LANGUAGE, OcrLine, OcrResult, OcrWord

BLANK = 1
SAME_LINE = 4.0  # points between baselines that still count as one line
DRAWN_TWICE = 1.2  # points between the two copies of a bold letter


def _table(runs: Mapping[int, str]) -> dict[int, str]:
    """``{34: "ሀሁ"}`` means sign 34 is ሀ and sign 35 is ሁ."""

    signs = {first + step: letter for first, run in runs.items() for step, letter in enumerate(run)}
    return {BLANK: " ", **signs}


PRIMARY = _table(
    {
        8: "።()", 14: "-./0123456789፣፤«", 31: "»?", 34: "ሀሁ", 37: "ሃሄህሆለሉሊላሌልሎመሙሚማሜምሞረሩሪራ",
        65: "ርሮሰሱሲሳሴስሶሸሹ", 77: "ሻ", 79: "ሽሾቀቁቂቃቄቅቆበቡቢ", 95: "ባቤብቦተቱቲታቴትቶቸቹ", 109: "ቻቼች",
        113: "ነኑኒናኔንኖኘኙ", 123: "ኛ", 125: "ኝ", 127: "አ", 129: "ኢ", 131: "ኤእኦከኩ", 137: "ካ",
        139: "ክኮወዉዊዋ", 146: "ውዎዘዙዚዛዜዝዞየዩ", 158: "ያዬይዮደዱዲዳዴድዶጀጁጂጃ", 174: "ጅጆገጉጊጋጌግጎጠጡጢጣ",
        188: "ጥጦጨ", 193: "ጫ", 195: "ጭ", 197: "ጸጹ", 200: "ጻ", 202: "ጽጾፈፉፊፋ", 209: "ፍፎ",
    }
)
SECONDARY = _table(
    {
        17: "ሐ", 20: "ሓሔሕ", 34: "ሠሡ", 37: "ሣ", 39: "ሥ", 55: "ኀ", 58: "ኃ", 62: "ሏ", 76: "ጧ",
        82: "ዐ", 85: "ዓ", 87: "ዕ", 94: "ኽ", 113: "ኳ", 115: "ጐ", 118: "ጓ", 133: "ኋ", 135: "ፀ",
        145: "ጳጴጵ",
    }
)
FONTS = {"WashraPrimary": PRIMARY, "WashraxSecondary": SECONDARY}


class UnknownSignError(Exception):
    """The font has a sign that is not in the table yet. It is never guessed."""


@dataclass(frozen=True)
class _Typed:
    letter: str
    left: float
    right: float
    baseline: float
    size: float


def letter(font: str, sign: int) -> str:
    try:
        return FONTS[font][sign]
    except KeyError:
        raise UnknownSignError(f"{font} sign {sign} has no letter in the table") from None


def uses_washra(page: pymupdf.Page) -> bool:
    return any(font[3].split("+")[-1] in FONTS for font in page.get_fonts()) and any(
        span["font"] in FONTS and any(sign != BLANK for _code, sign, *_rest in span["chars"])
        for span in page.get_texttrace()
    )


def read_washra_page(page: pymupdf.Page) -> OcrResult:
    """The printed lines and words with their places, in the same form as an OCR result."""

    scale = OCR_DPI / 72
    lines: list[OcrLine] = []
    words: list[OcrWord] = []
    for typed in _typed_lines(page):
        line_words = [_word(group, scale, len(lines)) for group in _split_at_blanks(typed)]
        if not line_words:
            continue
        words.extend(line_words)
        lines.append(
            OcrLine(
                text=" ".join(word.text for word in line_words),
                confidence=100.0,
                left=min(word.left for word in line_words),
                top=min(word.top for word in line_words),
                right=max(word.right for word in line_words),
                bottom=max(word.bottom for word in line_words),
            )
        )
    return OcrResult(
        raw_text="\n".join(line.text for line in lines) + "\n",
        lines=tuple(lines),
        language=OCR_LANGUAGE,
        dpi=OCR_DPI,
        psm=0,
        preprocessing="washra_letters",
        image_width=round(page.rect.width * scale),
        image_height=round(page.rect.height * scale),
        mean_confidence=None,
        words=tuple(words),
    )


def join_split_words(
    lines: Sequence[str], split_words: Collection[str]
) -> tuple[list[str], set[str]]:
    """Put a word back together when a line end cut it, and report which ones.

    The PDF cuts words anywhere and does not mark it, so only words that a
    reader listed for this book are joined.
    """

    joined: list[str] = []
    used: set[str] = set()
    for line in lines:
        if joined and line:
            start, _space, last = joined[-1].rpartition(" ")
            first, _space, rest = line.partition(" ")
            if last + first in split_words:
                used.add(last + first)
                joined[-1] = f"{start} {last}{first}".strip()
                line = rest
        if line:
            joined.append(line)
    return joined, used


def _typed_lines(page: pymupdf.Page) -> Iterator[list[_Typed]]:
    found: list[_Typed] = []
    for span in page.get_texttrace():
        for code, sign, (x, y), box in span["chars"]:
            text = letter(span["font"], sign) if span["font"] in FONTS else chr(code)
            typed = _Typed(text, x, box[2], y, span["size"])
            if text.strip() and any(
                other.letter == text
                and abs(other.left - x) < DRAWN_TWICE
                and abs(other.baseline - y) < DRAWN_TWICE
                for other in found
            ):
                continue
            found.append(typed)
    line: list[_Typed] = []
    for typed in sorted(found, key=lambda item: (item.baseline, item.left)):
        if line and typed.baseline - line[0].baseline >= SAME_LINE:
            yield sorted(line, key=lambda item: item.left)
            line = []
        line.append(typed)
    if line:
        yield sorted(line, key=lambda item: item.left)


def _split_at_blanks(line: Sequence[_Typed]) -> Iterator[list[_Typed]]:
    group: list[_Typed] = []
    for typed in line:
        if typed.letter.strip():
            group.append(typed)
        elif group:
            yield group
            group = []
    if group:
        yield group


def _word(group: Sequence[_Typed], scale: float, line: int) -> OcrWord:
    size = max(typed.size for typed in group)
    return OcrWord(
        text="".join(typed.letter for typed in group),
        confidence=100.0,
        left=round(group[0].left * scale),
        top=round((group[0].baseline - 0.8 * size) * scale),
        right=round(max(typed.right for typed in group) * scale),
        bottom=round((group[0].baseline + 0.2 * size) * scale),
        block=1,
        paragraph=1,
        line=line,
    )
