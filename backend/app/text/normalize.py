"""Search-only normalization of Amharic spelling variants.

Amharic writes some sounds with more than one letter series. Users, editors
and OCR pick different ones, so a query and a passage can mean the same word
and still differ letter by letter. ``search_form`` maps each variant to one
form for matching only. Text shown to users and quoted in citations is never
normalized.

Merged (every vowel order maps to the same order):
- ሐ, ኀ → ሀ     ሠ → ሰ     ዐ → አ     ፀ → ጸ
- 4th order of the h and glottal series to the 1st (ሃ → ሀ, ኣ → አ), which
  sound the same in Amharic
- labialized ዉ → ው («ነዉ» / «ነው»)

Deliberately not merged: different vowels of one series, such as አ (a) and
እ (i). OCR confuses them («አግዚአብሔር»), but merging them would make
distinct words collide; that needs a word-level correction instead.

Ge'ez keeps these letters distinct. The mapping is applied to queries and
passages alike, so it changes what matches, never the stored text.
"""

from __future__ import annotations

import re

_SERIES = {
    0x1210: 0x1200,  # ሐ → ሀ
    0x1280: 0x1200,  # ኀ → ሀ
    0x1220: 0x1230,  # ሠ → ሰ
    0x12D0: 0x12A0,  # ዐ → አ
    0x1340: 0x1338,  # ፀ → ጸ
}
_TABLE: dict[int, str] = {}
for source, target in _SERIES.items():
    for order in range(8):
        _TABLE[source + order] = chr(target + order)
_TABLE[0x1288] = chr(0x1200)  # ኈ (labialized ኀ) → ሀ
_TABLE[0x12C9] = "ው"  # ዉ → ው
_FOURTH_TO_FIRST = {0x1203: "ሀ", 0x12A3: "አ"}  # ሃ → ሀ, ኣ → አ
_SEPARATOR_RE = re.compile(r"[፡፣፤፥፦]+")
_SPACE_RE = re.compile(r"\s+")
_DOUBLE_STOP_RE = re.compile(r"፡፡|::")


def search_form(text: str) -> str:
    """Matching form of ``text``: spelling variants merged, separators spaced."""

    text = _DOUBLE_STOP_RE.sub("።", text)
    text = text.translate(_TABLE)
    text = "".join(_FOURTH_TO_FIRST.get(ord(char), char) for char in text)
    text = _SEPARATOR_RE.sub(" ", text)
    text = re.sub(r"\s+።", "።", text)
    return _SPACE_RE.sub(" ", text).strip()
