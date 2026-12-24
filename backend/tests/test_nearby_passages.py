from app.answers.passages import ParentCorpus, nearby_passages


def _corpus() -> ParentCorpus:
    chunks = [
        {
            "chunk_id": f"{book}:chunk-{n:04d}",
            "document_id": book,
            "text": "ጽሑፍ",
            "page_start": n,
            "page_end": n,
            "extraction_method": "ocr",
            "source_quality_score": 1.0,
        }
        for book, count in (("a", 12), ("b", 3))
        for n in range(1, count + 1)
    ]
    return ParentCorpus({"document_id": "combined", "source_filename": "x.pdf", "chunks": chunks})


def _nearby(*ids: str) -> list[str]:
    corpus = _corpus()
    best = [corpus.passage(rank, item, []) for rank, item in enumerate(ids, start=1)]
    found = nearby_passages(best, corpus)
    return [p.parent_chunk_id.replace("chunk-00", "") for p in found]


def test_a_list_that_runs_on_stays_together_with_the_best_first() -> None:
    assert _nearby("a:chunk-0006", "a:chunk-0002") == [
        "a:05", "a:06", "a:07", "a:08", "a:09", "a:01", "a:02", "a:03",
    ]
    assert _nearby("a:chunk-0004", "a:chunk-0003") == [f"a:0{n}" for n in range(2, 8)]


def test_neighbours_never_come_from_another_book() -> None:
    assert _nearby("a:chunk-0012") == ["a:11", "a:12"]
    assert _nearby("b:chunk-0001", "a:chunk-0012") == ["b:01", "b:02", "b:03", "a:11", "a:12"]
