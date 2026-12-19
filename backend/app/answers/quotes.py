"""Find a model's quote inside stored text.

Only letters and digits are compared, so spacing and punctuation never
matter. A few different letters are allowed because the model tends to fix
OCR spelling silently. Callers must show the stored text at the returned
offsets, never the model's own copy.
"""

from __future__ import annotations

MIN_LETTERS = 8
MAX_DIFFERENCE = 0.15


def letters_with_offsets(text: str) -> tuple[str, list[int]]:
    offsets = [index for index, char in enumerate(text) if char.isalnum()]
    return "".join(text[index] for index in offsets), offsets


def find_letters(needle: str, haystack: str) -> tuple[int, int] | None:
    """Best span of ``needle`` in ``haystack``; both hold letters only."""

    if len(needle) < MIN_LETTERS or not haystack:
        return None
    exact = haystack.find(needle)
    if exact >= 0:
        return exact, exact + len(needle)
    return _closest(needle, haystack, int(len(needle) * MAX_DIFFERENCE))


def find_span(needle: str, haystack: str) -> tuple[int, int] | None:
    """Offsets of ``needle`` in ``haystack``, as whole words with closing punctuation."""

    letters, offsets = letters_with_offsets(haystack)
    span = find_letters(letters_with_offsets(needle)[0], letters)
    if span is None:
        return None
    start, end = offsets[span[0]], offsets[span[1] - 1] + 1
    while start > 0 and haystack[start - 1].isalnum():
        start -= 1
    while end < len(haystack) and haystack[end].isalnum():
        end += 1
    while end < len(haystack) and not haystack[end].isalnum() and not haystack[end].isspace():
        end += 1
    return start, end


def _closest(needle: str, haystack: str, limit: int) -> tuple[int, int] | None:
    """Edit distance where the match may start and end anywhere in haystack."""

    width = len(haystack)
    costs = [0] * (width + 1)
    starts = list(range(width + 1))
    for row, letter in enumerate(needle, start=1):
        new_costs, new_starts = [row], [0]
        for column in range(1, width + 1):
            cost = costs[column - 1] + (letter != haystack[column - 1])
            start = starts[column - 1]
            if costs[column] + 1 < cost:
                cost, start = costs[column] + 1, starts[column]
            if new_costs[-1] + 1 < cost:
                cost, start = new_costs[-1] + 1, new_starts[-1]
            new_costs.append(cost)
            new_starts.append(start)
        costs, starts = new_costs, new_starts
    end = min(range(width + 1), key=costs.__getitem__)
    if costs[end] > limit or starts[end] >= end:
        return None
    return starts[end], end
