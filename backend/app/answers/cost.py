"""Count what one question costs, from the token numbers Gemini reports.

Prices are for gemini-3.5-flash-lite. Set GEMINI_USD_PER_MILLION_INPUT and
GEMINI_USD_PER_MILLION_OUTPUT when GEMINI_MODEL changes.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

# A request that reported no tokens may still be paid for, so it counts as a very long one.
UNKNOWN_REQUEST_USD = 0.07


@dataclass
class Meter:
    usd: float = 0.0


_meter: ContextVar[Meter | None] = ContextVar("gemini_meter", default=None)


@contextmanager
def metered() -> Iterator[Meter]:
    """Add up every Gemini request made inside this block."""

    meter = Meter()
    token = _meter.set(meter)
    try:
        yield meter
    finally:
        _meter.reset(token)


def record_usage(usage: object) -> None:
    """Add one request. ``usage`` is Gemini's usageMetadata, or None when there was none."""

    meter = _meter.get()
    if meter is not None:
        meter.usd += _usd(usage)


def _usd(usage: object) -> float:
    prompt = usage.get("promptTokenCount") if isinstance(usage, dict) else None
    total = usage.get("totalTokenCount") if isinstance(usage, dict) else None
    if not isinstance(prompt, int) or not isinstance(total, int):
        return UNKNOWN_REQUEST_USD
    # Everything after the prompt is output, and thinking is priced like the answer.
    return (
        prompt * _price("GEMINI_USD_PER_MILLION_INPUT", 0.30)
        + (total - prompt) * _price("GEMINI_USD_PER_MILLION_OUTPUT", 2.50)
    ) / 1_000_000


def _price(name: str, default: float) -> float:
    return float(os.environ.get(name, "").strip() or default)
