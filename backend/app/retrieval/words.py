"""Find passages that share words with a question, however they are inflected.

Embeddings compare whole meanings and can miss the one passage that uses the
question's own words. Amharic joins prefixes and suffixes to a word, so this
compares three-letter pieces of words («መናዘዝ» and «በመናዘዝና») instead of words.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.preparation.retrieval_units import parent_chunk_id
from app.retrieval.hybrid_experiment import Bm25Index, is_url_only_passage, tokenize
from app.text.normalize import search_form

_PIECE_LETTERS = 3


class WordIndex:
    """BM25 over word pieces of the retrieval units in the live index."""

    def __init__(self, units: Sequence[tuple[str, str]]) -> None:
        documents = [
            (unit_id, _pieces(text)) for unit_id, text in units if not is_url_only_passage(text)
        ]
        self._index = Bm25Index(documents) if documents else None

    def parents(self, question: str, limit: int) -> list[str]:
        """The best matching parent chunk ids, best first."""

        if self._index is None:
            return []
        found: list[str] = []
        for row in self._index.rank(_pieces(question)):
            if float(row["score"]) <= 0 or len(found) == limit:
                break
            parent = parent_chunk_id(str(row["unit_id"]))
            if parent not in found:
                found.append(parent)
        return found


def _pieces(text: str) -> str:
    pieces: list[str] = []
    for word in tokenize(search_form(text)):
        last = max(1, len(word) - _PIECE_LETTERS + 1)
        pieces.extend(word[start : start + _PIECE_LETTERS] for start in range(last))
    return " ".join(pieces)
