"""Fusion and URL-only filtering for the offline retrieval experiment."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.retrieval.hybrid_experiment import (
    Bm25Index,
    cutoff_changes,
    exclude_units,
    is_url_only_passage,
    parent_ids_in_rank_order,
    question_parent_judgment,
    recall_totals,
    reciprocal_rank_fusion,
    require_same_members,
    supporting_rank_changes,
    tokenize,
    url_only_ids,
)

BACKEND = Path(__file__).resolve().parents[1]
PROCESSED = BACKEND / "data" / "processed"


def test_tokenizer_keeps_amharic_words_and_drops_punctuation() -> None:
    assert tokenize("መስጠት። ተደብቆ") == ["መስጠት", "ተደብቆ"]
    assert tokenize("WWW.EthiopianOrthodox.ORG") == [
        "www",
        "ethiopianorthodox",
        "org",
    ]


def test_bm25_ranks_the_overlapping_passage_first_and_breaks_ties_by_id() -> None:
    index = Bm25Index(
        [
            ("sabbath", "ሰንበት የዕረፍት ቀን ስጦታ ነው"),
            ("theft", "ሌብነት ተደብቆ መውሰድ ነው። መስጠት የሚገባውን አለመስጠትም ስርቆት ነው"),
            ("common", "ሰው መስጠት ይችላል"),
        ]
    )

    ranking = index.rank("ተደብቆ መውሰድ")

    assert [row["unit_id"] for row in ranking] == ["theft", "common", "sabbath"]
    assert ranking[0]["rank"] == 1
    tied = Bm25Index([("b", "አንድ ቃል"), ("a", "አንድ ቃል")])
    assert [row["unit_id"] for row in tied.rank("ቃል")] == ["a", "b"]


def test_bm25_rejects_duplicate_documents() -> None:
    with pytest.raises(ValueError, match="unique"):
        Bm25Index([("a", "አንድ"), ("a", "ሁለት")])


def test_rrf_uses_ranks_and_can_disagree_with_added_raw_scores() -> None:
    fillers = [f"d{index:02d}" for index in range(1, 41)]
    dense = fillers[:8] + ["target"] + fillers[8:]
    lexical = ["target"] + fillers[20:] + fillers[:20]

    fused = reciprocal_rank_fusion([dense, lexical], k=60)

    assert fused[0].unit_id == "target"
    assert fused[0].component_ranks == (9, 1)
    dense_score = {unit_id: 100 - index for index, unit_id in enumerate(dense)}
    lexical_score = {unit_id: 0.0 for unit_id in lexical}
    lexical_score["target"] = 0.2
    added = sorted(
        dense,
        key=lambda unit_id: -(dense_score[unit_id] + lexical_score[unit_id]),
    )
    assert added[0] == "d01"
    assert parent_ids_in_rank_order(item.unit_id for item in fused)[0] == "target"


def test_rrf_tie_breaks_on_the_first_ranking_then_unit_id() -> None:
    fused = reciprocal_rank_fusion([["a", "b"], ["b", "a"]], k=60)

    assert [item.unit_id for item in fused] == ["a", "b"]
    assert fused[0].rrf_score == pytest.approx(fused[1].rrf_score)
    repeated = reciprocal_rank_fusion([["a", "b"], ["b", "a"]], k=60)
    assert [item.unit_id for item in repeated] == [item.unit_id for item in fused]


def test_rrf_rejects_invalid_input() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        reciprocal_rank_fusion([["a"], ["a"]], k=-1)
    with pytest.raises(ValueError, match="duplicate"):
        reciprocal_rank_fusion([["a", "a"], ["a"]], k=60)
    with pytest.raises(ValueError, match="same units"):
        require_same_members([["a", "b"], ["a"]])


def test_parent_collapse_matches_the_production_width() -> None:
    unit_ids = [
        "doc:chunk-0001:unit-01",
        "doc:chunk-0001:unit-02",
        "doc:chunk-0002:unit-01",
        "doc:chunk-0003:unit-01",
        "doc:chunk-0004:unit-01",
        "doc:chunk-0005:unit-01",
        "doc:chunk-0006:unit-01",
    ]

    assert parent_ids_in_rank_order(unit_ids, width=5) == [
        "doc:chunk-0001",
        "doc:chunk-0002",
        "doc:chunk-0003",
        "doc:chunk-0004",
        "doc:chunk-0005",
    ]
    assert parent_ids_in_rank_order(unit_ids)[-1] == "doc:chunk-0006"
    with pytest.raises(ValueError, match="width"):
        parent_ids_in_rank_order(unit_ids, width=0)


def test_recall_counts_either_parent_and_skips_the_ineligible_question() -> None:
    missed = question_parent_judgment(
        question_id="sample-miss",
        metric_eligible=True,
        relevant_parent_ids=["p7"],
        parent_ids=[f"p{index}" for index in range(1, 8)],
    )
    hit = question_parent_judgment(
        question_id="sample-hit",
        metric_eligible=True,
        relevant_parent_ids=["early", "late"],
        parent_ids=["other", "early", "late"],
    )
    excluded = question_parent_judgment(
        question_id="direct-01",
        metric_eligible=False,
        relevant_parent_ids=[],
        parent_ids=["anywhere"],
    )

    assert missed["first_relevant_parent_rank"] == 7
    assert missed["hits"] == {"3": False, "5": False, "10": True}
    assert hit["supporting_parents"] == [
        {"parent_chunk_id": "early", "rank": 2},
        {"parent_chunk_id": "late", "rank": 3},
    ]
    totals = recall_totals([missed, hit, excluded])
    assert totals["eligible"] == 2
    assert totals["hits"] == {"3": 1, "5": 1, "10": 2}
    with pytest.raises(ValueError, match="metric-eligible"):
        question_parent_judgment(
            question_id="empty",
            metric_eligible=True,
            relevant_parent_ids=[],
            parent_ids=["p1"],
        )


def test_cutoff_and_rank_changes_keep_question_identity_generic() -> None:
    dense = [
        question_parent_judgment(
            question_id="q1",
            metric_eligible=True,
            relevant_parent_ids=["kept", "moved"],
            parent_ids=["kept", "moved"],
        )
    ]
    hybrid = [
        question_parent_judgment(
            question_id="q1",
            metric_eligible=True,
            relevant_parent_ids=["kept", "moved"],
            parent_ids=["kept", "other", "moved"],
        )
    ]

    assert cutoff_changes(dense, hybrid) == {"improved": [], "regressed": []}
    assert supporting_rank_changes(dense, hybrid) == [
        {
            "question_id": "q1",
            "metric_eligible": True,
            "parent_chunk_id": "moved",
            "dense_rank": 2,
            "hybrid_rank": 3,
        }
    ]


def test_url_only_filter_drops_the_address_and_leaves_answer_text() -> None:
    records = [
        {
            "unit_id": "halewotegziabher:chunk-0005:unit-01",
            "rank": 1,
            "text": "www.ethiopianorthodox.org",
        },
        {
            "unit_id": "halewotegziabher:chunk-0001:unit-01",
            "rank": 2,
            "text": "አግዚአብሔር\nwww.ethiopianorthodox.org",
        },
    ]
    before = json.dumps(records)

    kept = exclude_units(records, {"halewotegziabher:chunk-0005:unit-01"})

    assert json.dumps(records) == before
    assert [row["unit_id"] for row in kept] == ["halewotegziabher:chunk-0001:unit-01"]
    assert kept[0]["rank"] == 1
    assert is_url_only_passage("  www.ethiopianorthodox.org  ")
    assert not is_url_only_passage("አግዚአብሔር www.ethiopianorthodox.org")
    assert not is_url_only_passage("")


def test_prepared_corpus_keeps_the_url_page_and_names_only_that_unit() -> None:
    found: list[str] = []
    for name in (
        "10commandments.retrieval-units.json",
        "meron.retrieval-units.json",
        "halewotegziabher.retrieval-units.json",
    ):
        document = json.loads((PROCESSED / name).read_text(encoding="utf-8"))
        found.extend(url_only_ids(document["units"], id_field="chunk_id"))

    chunks = json.loads(
        (PROCESSED / "halewotegziabher.chunks.json").read_text(encoding="utf-8")
    )
    url_chunks = [
        chunk["chunk_id"]
        for chunk in chunks["chunks"]
        if is_url_only_passage(chunk["text"])
    ]

    assert found == ["halewotegziabher:chunk-0005:unit-01"]
    assert url_chunks == ["halewotegziabher:chunk-0005"]
    assert chunks["chunks"][-1]["text"] == "www.ethiopianorthodox.org"
