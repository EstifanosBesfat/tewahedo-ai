"""Ethiopic numerals (፩ ፪ … ፲ ፳ … ፻) below 10,000."""

from __future__ import annotations

import re

_ETHIOPIC_NUMBER_RE = re.compile(
    r"^(?:(?P<hundreds_tens>[፲-፺])?(?P<hundreds_ones>[፩-፱])?(?P<hundred>፻))?"
    r"(?P<tens>[፲-፺])?(?P<ones>[፩-፱])?$"
)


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


def to_ethiopic_number(value: int) -> str:
    """Write 1-9999 in Ethiopic numerals, e.g. 27 -> ፳፯, 234 -> ፪፻፴፬."""

    if not 1 <= value <= 9999:
        raise ValueError("Ethiopic numerals are supported from 1 to 9999")

    def below_hundred(number: int) -> str:
        tens, ones = divmod(number, 10)
        return (chr(0x1371 + tens) if tens else "") + (chr(0x1368 + ones) if ones else "")

    hundreds, rest = divmod(value, 100)
    prefix = ""
    if hundreds:
        prefix = ("" if hundreds == 1 else below_hundred(hundreds)) + "፻"
    return prefix + below_hundred(rest)
