"""Offline dense-plus-lexical retrieval experiment.

This module ranks prepared units with Okapi BM25, fuses that order with a
dense ranking by Reciprocal Rank Fusion, and can drop URL-only pages from an
experiment candidate list. Live search reuses is_url_only_passage so the
church-site address does not occupy an answer slot. This module does not
read or write the vector index.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.retrieval.evaluation import collapse_units_to_parents

# Apache Lucene BM25Similarity defaults.
BM25_K1 = 1.2
BM25_B = 0.75
# Cormack, Clarke, and Buettcher, SIGIR 2009.
RRF_K = 60
RECALL_CUTOFFS = (3, 5, 10)
PROMPT_PARENT_WIDTH = 5
PROMPT_PASSAGE_LIMIT = 3

# U+1360–U+1368 are Ethiopic punctuation, including the word space and full stop.
_TOKEN_RE = re.compile(
    r"[0-9A-Za-z\u1200-\u135F\u1369-\u137C\u1380-\u1399\u2D80-\u2DDF\uAB00-\uAB2F]+"
)
_URL_ONLY_RE = re.compile(
    r"(?:https?://)?(?:www\.)?ethiopianorthodox\.org\.?",
    re.IGNORECASE,
)
_MISSING_RANK = 10**9


def tokenize(text: str) -> list[str]:
    """Split on punctuation and keep Ethiopic, Latin, and digit tokens.

    There is no Amharic stemmer. A token keeps the surface form stored in
    the unit, with Latin letters lowercased.
    """

    return [match.group(0).lower() for match in _TOKEN_RE.finditer(text)]


def is_url_only_passage(text: str) -> bool:
    """True when the stored text is only the church site address.

    A passage that also contains answer text stays eligible. The source
    corpus is not modified by this check.
    """

    compact = "".join(text.split())
    if not compact:
        return False
    return _URL_ONLY_RE.fullmatch(compact) is not None


def url_only_ids(
    records: Sequence[Mapping[str, object]],
    *,
    id_field: str,
    text_field: str = "text",
) -> list[str]:
    """Return ids whose stored text is only the site address, in input order."""

    found: list[str] = []
    for record in records:
        if is_url_only_passage(str(record[text_field])):
            found.append(str(record[id_field]))
    return found


def exclude_units(
    records: Sequence[Mapping[str, object]],
    excluded_ids: set[str],
    *,
    id_field: str = "unit_id",
) -> list[dict[str, object]]:
    """Copy a ranked candidate list without the excluded units.

    Ranks are assigned again from 1 in the surviving order. The input
    records and any source corpus stay as they were.
    """

    kept: list[dict[str, object]] = []
    for record in records:
        if str(record[id_field]) in excluded_ids:
            continue
        kept.append(dict(record))
    if kept and "rank" in kept[0]:
        for index, record in enumerate(kept, start=1):
            record["rank"] = index
    return kept


class Bm25Index:
    """Lucene-style BM25 over the experiment's retrieval units.

    score(q, d) sums, once per query term,
    IDF(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * |d| / avgdl)),
    where IDF(t) = ln(1 + (N - df + 0.5) / (df + 0.5)).
    Repeated query terms are not given extra weight. k1 is 1.2 and b is 0.75.
    """

    def __init__(
        self,
        documents: Sequence[tuple[str, str]],
        *,
        k1: float = BM25_K1,
        b: float = BM25_B,
    ) -> None:
        if k1 < 0 or not 0 <= b <= 1:
            raise ValueError("BM25 k1 must be non-negative and b must be in [0, 1]")
        if not documents:
            raise ValueError("BM25 index needs at least one document")
        identifiers = [document_id for document_id, _text in documents]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("BM25 document ids must be unique")

        tokenized = [tokenize(text) for _document_id, text in documents]
        lengths = [len(tokens) for tokens in tokenized]
        average_length = sum(lengths) / len(lengths)
        document_frequency: dict[str, int] = {}
        term_frequencies: list[dict[str, int]] = []
        for tokens in tokenized:
            counts: dict[str, int] = {}
            for token in tokens:
                counts[token] = counts.get(token, 0) + 1
            term_frequencies.append(counts)
            for token in counts:
                document_frequency[token] = document_frequency.get(token, 0) + 1

        collection_size = len(documents)
        self.k1 = k1
        self.b = b
        self._ids = identifiers
        self._lengths = lengths
        self._average_length = average_length if average_length else 1.0
        self._term_frequencies = term_frequencies
        self._idf = {
            token: math.log(1.0 + (collection_size - frequency + 0.5) / (frequency + 0.5))
            for token, frequency in document_frequency.items()
        }

    def rank(self, query: str) -> list[dict[str, object]]:
        """Rank every indexed document. Ties break by document id."""

        terms = list(dict.fromkeys(tokenize(query)))
        scored = [
            (document_id, self._score(index, terms))
            for index, document_id in enumerate(self._ids)
        ]
        scored.sort(key=lambda item: (-item[1], item[0]))
        return [
            {"unit_id": document_id, "score": score, "rank": rank}
            for rank, (document_id, score) in enumerate(scored, start=1)
        ]

    def _score(self, index: int, terms: Sequence[str]) -> float:
        if not terms:
            return 0.0
        counts = self._term_frequencies[index]
        length_norm = self.k1 * (
            1.0 - self.b + self.b * self._lengths[index] / self._average_length
        )
        total = 0.0
        for term in terms:
            idf = self._idf.get(term)
            if idf is None:
                continue
            frequency = counts.get(term, 0)
            if frequency == 0:
                continue
            total += idf * (frequency * (self.k1 + 1.0)) / (frequency + length_norm)
        return total


@dataclass(frozen=True)
class FusedRank:
    """One unit after Reciprocal Rank Fusion."""

    unit_id: str
    rank: int
    rrf_score: float
    component_ranks: tuple[int | None, ...]


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]],
    *,
    k: int = RRF_K,
) -> list[FusedRank]:
    """Fuse ranked id lists. Raw scores are not an input.

    RRF(d) = sum over lists of 1 / (k + rank(d)) for each list that contains
    d. rank is 1-based. Missing ids receive no term from that list. Equal
    fusion scores break by the earlier list's rank, then later lists, then
    the unit id.
    """

    if k < 0:
        raise ValueError("RRF k must be non-negative")
    if len(rankings) < 2:
        raise ValueError("RRF needs at least two rankings")

    positions: list[dict[str, int]] = []
    for ranking in rankings:
        if len(ranking) != len(set(ranking)):
            raise ValueError("a ranking contains duplicate ids")
        positions.append(
            {unit_id: index for index, unit_id in enumerate(ranking, start=1)}
        )

    identifiers: set[str] = set()
    for mapping in positions:
        identifiers.update(mapping)

    scored: list[tuple[str, float, tuple[int | None, ...]]] = []
    for unit_id in identifiers:
        component_ranks = tuple(mapping.get(unit_id) for mapping in positions)
        score = sum(
            1.0 / (k + rank) for rank in component_ranks if rank is not None
        )
        scored.append((unit_id, score, component_ranks))

    def sort_key(
        item: tuple[str, float, tuple[int | None, ...]],
    ) -> tuple[float, tuple[int, ...], str]:
        unit_id, score, component_ranks = item
        rank_key = tuple(
            rank if rank is not None else _MISSING_RANK for rank in component_ranks
        )
        return (-score, rank_key, unit_id)

    scored.sort(key=sort_key)
    return [
        FusedRank(
            unit_id=unit_id,
            rank=index,
            rrf_score=score,
            component_ranks=component_ranks,
        )
        for index, (unit_id, score, component_ranks) in enumerate(scored, start=1)
    ]


def require_same_members(rankings: Sequence[Sequence[str]]) -> None:
    """Reject fused inputs that do not name the same units."""

    if len(rankings) < 2:
        raise ValueError("at least two rankings are required")
    members = [set(ranking) for ranking in rankings]
    if any(len(ranking) != len(member) for ranking, member in zip(rankings, members, strict=True)):
        raise ValueError("a ranking contains duplicate ids")
    if any(member != members[0] for member in members[1:]):
        raise ValueError("rankings do not cover the same units")


def parent_ids_in_rank_order(
    unit_ids: Sequence[str],
    width: int | None = None,
) -> list[str]:
    """Apply the production first-unique-parent collapse."""

    ordered = [str(unit_id) for unit_id in unit_ids]
    limit = len(ordered) if width is None else width
    if limit < 1:
        raise ValueError("width must be at least 1")
    return collapse_units_to_parents(ordered, width=limit)


def question_parent_judgment(
    *,
    question_id: str,
    metric_eligible: bool,
    relevant_parent_ids: Sequence[str],
    parent_ids: Sequence[str],
    cutoffs: Sequence[int] = RECALL_CUTOFFS,
) -> dict[str, object]:
    """Score one collapsed parent list without changing the cutoff rule.

    A cutoff is a hit when any labeled supporting parent is inside it.
    direct-01 stays out of the denominator through metric_eligible.
    """

    if metric_eligible and not relevant_parent_ids:
        raise ValueError(f"{question_id} is metric-eligible but has no relevant parents")
    if any(cutoff < 1 for cutoff in cutoffs):
        raise ValueError("recall cutoffs must be positive")

    position: dict[str, int] = {}
    for index, parent_id in enumerate(parent_ids, start=1):
        if parent_id in position:
            raise ValueError("duplicate parent in collapsed ranking")
        position[parent_id] = index

    labels = [
        {"parent_chunk_id": parent_id, "rank": position.get(parent_id)}
        for parent_id in relevant_parent_ids
    ]
    present = [row["rank"] for row in labels if isinstance(row["rank"], int)]
    first = min(present) if present else None
    return {
        "question_id": question_id,
        "metric_eligible": metric_eligible,
        "relevant_parent_ids": list(relevant_parent_ids),
        "first_relevant_parent_rank": first,
        "supporting_parents": labels,
        "hits": {
            str(cutoff): first is not None and first <= cutoff for cutoff in cutoffs
        },
    }


def recall_totals(
    judgments: Sequence[Mapping[str, object]],
    cutoffs: Sequence[int] = RECALL_CUTOFFS,
) -> dict[str, object]:
    """Count metric-eligible hits. Ineligible questions stay in the rows only."""

    eligible = [row for row in judgments if row["metric_eligible"]]
    hits: dict[str, int] = {}
    for cutoff in cutoffs:
        key = str(cutoff)
        hits[key] = sum(
            1
            for row in eligible
            if isinstance(row.get("hits"), Mapping) and row["hits"].get(key) is True
        )
    return {
        "eligible": len(eligible),
        "hits": hits,
        "cutoffs": list(cutoffs),
    }


def supporting_rank_changes(
    dense_judgments: Sequence[Mapping[str, object]],
    hybrid_judgments: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """List labeled parents whose hybrid rank differs from the dense rank."""

    hybrid_by_id = {str(row["question_id"]): row for row in hybrid_judgments}
    changes: list[dict[str, object]] = []
    for dense in dense_judgments:
        question_id = str(dense["question_id"])
        hybrid = hybrid_by_id[question_id]
        dense_labels = dense["supporting_parents"]
        hybrid_labels = hybrid["supporting_parents"]
        if not isinstance(dense_labels, list) or not isinstance(hybrid_labels, list):
            raise TypeError("supporting_parents must be a list")
        if len(dense_labels) != len(hybrid_labels):
            raise ValueError(f"{question_id} label counts differ")
        for dense_label, hybrid_label in zip(dense_labels, hybrid_labels, strict=True):
            if not isinstance(dense_label, Mapping) or not isinstance(hybrid_label, Mapping):
                raise TypeError("each supporting parent must be an object")
            parent_id = str(dense_label["parent_chunk_id"])
            if parent_id != str(hybrid_label["parent_chunk_id"]):
                raise ValueError(f"{question_id} label order differs")
            dense_rank = dense_label["rank"]
            hybrid_rank = hybrid_label["rank"]
            if dense_rank == hybrid_rank:
                continue
            changes.append(
                {
                    "question_id": question_id,
                    "metric_eligible": bool(dense["metric_eligible"]),
                    "parent_chunk_id": parent_id,
                    "dense_rank": dense_rank,
                    "hybrid_rank": hybrid_rank,
                }
            )
    return changes


def cutoff_changes(
    dense_judgments: Sequence[Mapping[str, object]],
    hybrid_judgments: Sequence[Mapping[str, object]],
) -> dict[str, list[dict[str, object]]]:
    """Separate official-cutoff gains from losses. Ineligible rows are omitted."""

    hybrid_by_id = {str(row["question_id"]): row for row in hybrid_judgments}
    improved: list[dict[str, object]] = []
    regressed: list[dict[str, object]] = []
    for dense in dense_judgments:
        if not dense["metric_eligible"]:
            continue
        question_id = str(dense["question_id"])
        hybrid = hybrid_by_id[question_id]
        dense_hits = dense["hits"]
        hybrid_hits = hybrid["hits"]
        if not isinstance(dense_hits, Mapping) or not isinstance(hybrid_hits, Mapping):
            raise TypeError("hits must be an object")
        for cutoff in dense_hits:
            before = dense_hits[cutoff] is True
            after = hybrid_hits.get(cutoff) is True
            if before == after:
                continue
            change = {
                "question_id": question_id,
                "cutoff": int(cutoff),
                "dense_rank": dense["first_relevant_parent_rank"],
                "hybrid_rank": hybrid["first_relevant_parent_rank"],
            }
            if after:
                improved.append(change)
            else:
                regressed.append(change)
    return {"improved": improved, "regressed": regressed}
