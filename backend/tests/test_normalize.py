"""Search-only Amharic normalization: same-sounding letters share one form."""

from __future__ import annotations

from app.text.normalize import search_form


def test_homophone_series_map_to_one_form_in_every_order() -> None:
    assert search_form("ሐዋርያት") == search_form("ሀዋርያት")
    assert search_form("ኀይል") == search_form("ሀይል")
    assert search_form("ሠራ") == "ሰራ"
    assert search_form("ዐሥራ") == "አስራ"
    assert search_form("ፀሐይ") == "ጸሀይ"
    # Each vowel order maps to the same order: ሑ → ሁ, ሡ → ሱ, ዖ → ኦ, ፆ → ጾ.
    assert search_form("ሑሡዖፆ") == "ሁሱኦጾ"


def test_first_and_fourth_order_of_h_and_glottal_series_match() -> None:
    assert search_form("ሃይማኖት") == search_form("ሀይማኖት")
    assert search_form("ኣእምሮ") == search_form("አእምሮ")
    assert search_form("ዓለም") == search_form("አለም")


def test_labialized_wu_matches_the_sixth_order_we() -> None:
    assert search_form("ነዉ") == search_form("ነው") == "ነው"


def test_different_vowels_are_not_merged() -> None:
    # አ (a) and እ (i) are different vowels, not a spelling variant.
    assert search_form("አግዚአብሔር") != search_form("እግዚአብሔር")


def test_word_separators_become_spaces_and_spacing_is_collapsed() -> None:
    assert search_form("ቅዱስ ፡ ቅብዕ ፡  ነው።") == "ቅዱስ ቅብእ ነው።"  # ዕ is in the ዐ series
    # «፡፡» is the older way of writing the full stop «።».
    assert search_form("ቅብዕ ነው ፡፡ ቃሉ") == search_form("ቅብዕ ነው። ቃሉ") == "ቅብእ ነው። ቃሉ"


def test_idempotent_and_leaves_other_scripts_alone() -> None:
    text = "ዐሥራ ሁለቱ ሐዋርያት 12 Apostles"
    assert search_form(search_form(text)) == search_form(text)
    assert search_form(text).endswith("12 Apostles")
