"""Rank metrics on collapsed parent lists. Pure functions, no model."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from app.retrieval.evaluation import ndcg_at_k, reciprocal_rank


def test_reciprocal_rank_uses_first_relevant_parent() -> None:
    assert reciprocal_rank(["a", "b", "c"], ["c", "b"]) == pytest.approx(1 / 2)


def test_reciprocal_rank_is_zero_when_nothing_relevant_is_retrieved() -> None:
    assert reciprocal_rank(["a", "b"], ["z"]) == 0.0


def test_reciprocal_rank_ignores_hits_past_k() -> None:
    assert reciprocal_rank(["a", "b", "c"], ["c"], k=2) == 0.0


def test_ndcg_is_one_for_ideal_order() -> None:
    assert ndcg_at_k(["r1", "r2", "x"], ["r1", "r2"], k=5) == pytest.approx(1.0)


def test_ndcg_discounts_a_late_single_hit() -> None:
    expected = (1 / math.log2(3 + 1)) / 1.0
    assert ndcg_at_k(["x", "y", "r"], ["r"], k=5) == pytest.approx(expected)


def test_ndcg_ideal_is_capped_by_k() -> None:
    # Three relevant parents but k=2: the ideal is two hits at ranks 1 and 2.
    score = ndcg_at_k(["r1", "x"], ["r1", "r2", "r3"], k=2)
    ideal = 1 + 1 / math.log2(3)
    assert score == pytest.approx(1 / ideal)


def test_ndcg_is_zero_without_relevant_parents() -> None:
    assert ndcg_at_k(["a"], [], k=5) == 0.0


def test_bge_m3_runtime_prefers_the_pinned_local_model(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import app.retrieval.runtime as runtime

    model_dir = tmp_path / "tewahedo-bge-m3"
    model_dir.mkdir()
    (model_dir / "config.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(runtime, "DEFAULT_BGE_M3_MODEL_DIR", model_dir)
    assert runtime.default_bge_m3_model_path() == model_dir

    monkeypatch.setattr(runtime, "DEFAULT_BGE_M3_MODEL_DIR", tmp_path / "missing")
    assert runtime.default_bge_m3_model_path() is None
