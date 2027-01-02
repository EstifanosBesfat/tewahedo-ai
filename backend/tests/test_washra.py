"""Reading pages typed in the old Washra fonts from their own letters.

The expected lines were read from the printed pages of ህላዌ እግዚአብሔር and ምስጢረ ሜሮን, whose PDFs are in git.
"""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf
import pytest

from app.ingestion.extractor import extract_pdf
from app.ingestion.washra import (
    PRIMARY,
    SECONDARY,
    UnknownSignError,
    join_split_words,
    letter,
    read_washra_page,
    uses_washra,
)
from scripts import extract_pdf as extract_script
from scripts import record_positions

DATA = Path(__file__).resolve().parents[1] / "data"
BOOK = DATA / "raw" / "halewotegziabher.pdf"
MERON = DATA / "raw" / "meron.pdf"


def no_ocr(page: pymupdf.Page) -> str:
    raise AssertionError("the typed letters must be used, not a picture")


@pytest.fixture(scope="module")
def lines() -> list[str]:
    with pymupdf.open(BOOK) as document:
        return [line.text for page in (0, 1) for line in read_washra_page(document[page]).lines]


def test_only_pages_typed_in_these_fonts_are_read_this_way() -> None:
    with pymupdf.open(BOOK) as document:
        assert [uses_washra(page) for page in document] == [True, True, False]
    with pymupdf.open(DATA / "raw" / "10commandments.pdf") as scan:
        assert not uses_washra(scan[0])


def test_words_the_picture_reading_got_wrong_are_right(lines: list[str]) -> None:
    text = "\n".join(lines)
    assert "ሥራውንም እያዩ ፈጣሪያቸውን አላወቁም" in text
    assert "እስከ አለንበት ዘመን ድረስ የአምልኮቱ ዓይነት ይለያይ እንጂ" in text
    assert "ሁሉን ካለመኖር ወደ መኖር አመጣ።" in text
    assert "(ኢሳ. 44፤6፣ ያዕ. 1፣17)" in text
    assert "እሄዳለው? ከፊትህስ ወዴት እሸሻለሁ?" in text
    assert "አግዚአብሔር" not in text


def test_a_bold_heading_that_is_drawn_twice_is_read_once(lines: list[str]) -> None:
    assert "እምነት" in lines
    assert "ሀልዎተ እግዚአብሔር (የእግዚአብሔር መኖር)" in lines


def test_the_books_own_typing_mistakes_stay(lines: list[str]) -> None:
    assert any("ነእርሱ ዘንድ ለውጥ የለም" in line for line in lines)


def test_every_sign_has_its_own_letter() -> None:
    letters = [text for table in (PRIMARY, SECONDARY) for text in table.values() if text.strip()]
    assert len(letters) == len(set(letters))
    assert letter("WashraPrimary", 127) == "አ"
    assert letter("WashraPrimary", 132) == "እ"


def test_an_unknown_sign_is_an_error_and_never_a_guess() -> None:
    with pytest.raises(UnknownSignError, match="WashraPrimary sign 9999"):
        letter("WashraPrimary", 9999)


def test_only_listed_words_are_joined_over_a_line_end() -> None:
    printed = ["የአንድ አምላክ መኖርን ነው። እግ", "ዚአብሔር ባይኖር ከጥንት ጀምሮ", "እስከ አለንበት ዘመን", "ነው", "፤ ቤተ"]
    joined, used = join_split_words(printed, {"እግዚአብሔር", "ነው፤"})
    assert joined == ["የአንድ አምላክ መኖርን ነው። እግዚአብሔር", "ባይኖር ከጥንት ጀምሮ", "እስከ አለንበት ዘመን", "ነው፤", "ቤተ"]
    assert used == {"እግዚአብሔር", "ነው፤"}


@pytest.mark.parametrize("book", [BOOK, MERON], ids=lambda path: path.stem)
def test_the_listed_split_words_of_a_book_all_stand_at_a_line_end(book: Path) -> None:
    listed = json.loads((DATA / "layouts" / f"{book.stem}.json").read_text(encoding="utf-8"))["split_words"]
    used: set[str] = set()
    with pymupdf.open(book) as document:
        for page in document:
            if uses_washra(page):
                used |= join_split_words([line.text for line in read_washra_page(page).lines], set(listed))[1]
    assert used == set(listed)


def test_text_at_the_top_of_a_page_is_kept() -> None:
    """The picture reading took the first lines of ምስጢረ ሜሮን page 2 for a page heading and dropped them."""

    extracted = extract_pdf(MERON, MERON.name, no_ocr, split_words=extract_script.split_words(MERON.name))
    first, second = extracted.pages
    assert second.text.startswith("2ኛ/ በደብተራ ኦሪት (በአገልግሎት ድንኳን) ዉስጥ ለእግዚአብሔር አገልግሎት")
    assert "የሚዉሉ የቤተ\nመቅደስ ንዋያት" in second.text
    assert "ከመንፈስ ቅዱስ መወለዱ ይረጋገጥለታል።" in first.text
    assert "በማቴዎስ ወንጌል ምዕ.6፣17-18" in first.text


def test_extraction_uses_the_typed_letters_and_no_ocr() -> None:
    extracted = extract_pdf(BOOK, BOOK.name, no_ocr, split_words={"እግዚአብሔር"})
    first, second, third = extracted.pages
    assert {page.extraction_method for page in extracted.pages} == {"pymupdf"}
    assert "እውነተኛ አምላክ መኖርን ነው። እግዚአብሔር\nባይኖር ሰው" in second.text
    assert "እግ\nዚአብሔር ባይኖር ሰው" in second.raw_text
    assert "ethiopianorthodox" not in first.text + second.text
    assert "www.ethiopianorthodox.org" in first.removed_fragments
    assert third.text == "www.ethiopianorthodox.org"


def test_the_extraction_script_uses_the_books_own_list(tmp_path: Path) -> None:
    assert extract_script.run(BOOK.name, output_dir=tmp_path) == 0
    saved = json.loads((tmp_path / "halewotegziabher.json").read_text(encoding="utf-8"))
    assert "የሌለው ዘለዓለማዊ አምላክ መኖሩና" in " ".join(saved["pages"][0]["text"].split())
    assert extract_script.split_words("10commandments.pdf") == []


# ምስጢረ ሜሮን joins this list when its new text goes into the app.
@pytest.mark.parametrize("book", [BOOK], ids=lambda path: path.stem)
def test_the_stored_text_is_what_the_typed_letters_say(book: Path) -> None:
    fresh = extract_pdf(book, book.name, no_ocr, split_words=extract_script.split_words(book.name))
    stored = json.loads((DATA / "extracted" / f"{book.stem}.json").read_text(encoding="utf-8"))
    assert [page.text for page in fresh.pages] == [page["text"] for page in stored["pages"]]


def test_highlights_use_the_typed_letters(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(record_positions, "ocr_page", no_ocr)
    page = record_positions._read_page(BOOK, 2)
    line = next(line for line in page["lines"] if line[0][0] == "ታሪክ፤")
    assert [word[0] for word in line[:4]] == ["ታሪክ፤", "በዚህ", "ዓለም", "አምልኮት"]
    _text, left, top, right, bottom = line[0]
    width, height = page["image_size"]
    # On the printed page the word starts 15% from the left and sits 22 to 23% from the top.
    assert 0.14 < left / width < 0.16 and right > left
    assert 0.20 < top / height < bottom / height < 0.24
