"""Quotes are mapped to the stored book text, or refused."""

from app.answers.quotes import find_span

TEXT = "መግቢያ ነው።\n\nሜሮን ማለት ቅዱስ ቅብዕ ነዉ። ቃሉ ግሪክ ሲሆን የአግዚአብሔርን ጸጋ ያመለክታል።"


def found(needle: str) -> str | None:
    span = find_span(needle, TEXT)
    return None if span is None else TEXT[span[0] : span[1]]


def test_exact_quote_includes_its_closing_punctuation() -> None:
    assert found("ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።") == "ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"


def test_spacing_and_punctuation_do_not_matter() -> None:
    assert found("ሜሮን  ማለት፣ ቅዱስ\nቅብዕ ነዉ") == "ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"


def test_a_corrected_ocr_letter_returns_the_stored_wording() -> None:
    assert found("ቃሉ ግሪክ ሲሆን የእግዚአብሔርን ጸጋ ያመለክታል") == "ቃሉ ግሪክ ሲሆን የአግዚአብሔርን ጸጋ ያመለክታል።"


def test_invented_or_tiny_quotes_are_refused() -> None:
    assert found("ጥምቀት ለድኅነት አስፈላጊ መሆኑን ያስተምራል") is None
    assert found("ሜሮን") is None
    assert found("") is None


def test_the_marked_text_never_stops_inside_a_word() -> None:
    assert found("ሜሮን ማለት ቅዱስ ቅብዕ ነው") == "ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"
    assert found("ሮን ማለት ቅዱስ ቅብዕ") == "ሜሮን ማለት ቅዱስ ቅብዕ"
