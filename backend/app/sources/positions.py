"""Locate quotes on scanned pages from recorded OCR word boxes."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.answers.quotes import find_letters, letters_with_offsets

Box = tuple[float, float, float, float]


class PositionStore:
    """Reads ``<directory>/<document_id>.json`` from scripts/record_positions.py."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._load = lru_cache(maxsize=16)(self._read)

    def locate(
        self,
        document_id: str,
        sha256: str,
        pages: tuple[int, int],
        quote: str,
    ) -> dict[int, list[Box]]:
        """One box per quoted line, as fractions of the page, keyed by PDF page.

        Empty when the document has no positions, they belong to another
        version of the PDF, or the quote is not found.
        """

        document = self._load(document_id)
        if document is None or document["sha256"] != sha256:
            return {}
        letters: list[str] = []
        owners: list[tuple[int, int, int]] = []
        selected = {
            page["pdf_page"]: page
            for page in document["pages"]
            if pages[0] <= page["pdf_page"] <= pages[1]
        }
        for number, page in selected.items():
            for line_index, line in enumerate(page["lines"]):
                for word_index, word in enumerate(line):
                    cleaned = letters_with_offsets(word[0])[0]
                    letters.append(cleaned)
                    owners.extend([(number, line_index, word_index)] * len(cleaned))
        span = find_letters(letters_with_offsets(quote)[0], "".join(letters))
        if span is None:
            return {}
        words: dict[tuple[int, int], list[list[Any]]] = {}
        for number, line_index, word_index in dict.fromkeys(owners[span[0] : span[1]]):
            word = selected[number]["lines"][line_index][word_index]
            words.setdefault((number, line_index), []).append(word)
        located: dict[int, list[Box]] = {}
        for (number, _line), members in words.items():
            width, height = selected[number]["image_size"]
            located.setdefault(number, []).append(
                (
                    round(min(w[1] for w in members) / width, 4),
                    round(min(w[2] for w in members) / height, 4),
                    round(max(w[3] for w in members) / width, 4),
                    round(max(w[4] for w in members) / height, 4),
                )
            )
        return located

    def _read(self, document_id: str) -> dict[str, Any] | None:
        # Large books are rebuilt from the PDF and kept out of git in books/.
        for folder in (self._directory, self._directory / "books"):
            path = folder / f"{document_id}.json"
            if path.is_file():
                return json.loads(path.read_text(encoding="utf-8"))
        return None
