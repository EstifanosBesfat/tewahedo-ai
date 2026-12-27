"""Make the live search index: every passage of the given books, as Gemini's numbers.

From backend/:
    .venv/Scripts/python.exe -m scripts.build_live_index

A free Gemini key allows 1,000 texts a day. When they are used up, the script
stops and keeps what it has; run the same command the next day to go on. The
index appears only when it is complete. Try a new book with --books and --out,
and run the answer test on that folder (TEWAHEDO_VECTOR_STORE) before it goes live.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from app.answers.env import load_backend_env
from app.answers.gemini import GeminiAnswerError
from app.answers.passages import ParentCorpus
from app.answers.sections import find_sections
from app.preparation.schemas import RetrievalUnitDocument
from app.retrieval.gemini_search import (
    DIMENSION,
    EMBEDDING_MODEL,
    GeminiEmbedder,
    passage_input,
    query_input,
)
from app.retrieval.hybrid_experiment import is_url_only_passage
from app.retrieval.live_index import IndexUnit, LiveIndex
from app.sources.corrections import CorrectionList
from app.sources.registry import SourceRegistry

DATA = Path(__file__).resolve().parents[1] / "data"
BOOKS = [
    "10commandments",
    "meron",
    "halewotegziabher",
    "tselot-slides",
    "yeniseha-hiywet",
    "semaetinet-ayamlitachu",
]
OUT = DATA / "vectorstore" / "gemini-6-books"
CACHE = DATA / "vectorstore" / "gemini-vectors.jsonl"
BUSY_SECONDS = 40.0


class Embedder(Protocol):
    def embed(self, inputs: Sequence[dict[str, Any]]) -> list[list[float]]: ...


class VectorCache:
    """Every vector paid for so far, one line each, so no text is ever sent twice."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._vectors: dict[str, list[float]] = {}
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                numbers = np.frombuffer(base64.b64decode(row["vector"]), dtype=np.float32)
                self._vectors[row["key"]] = numbers.tolist()

    def __contains__(self, item: dict[str, Any]) -> bool:
        return _key(item) in self._vectors

    def __getitem__(self, item: dict[str, Any]) -> list[float]:
        return self._vectors[_key(item)]

    def add(self, item: dict[str, Any], vector: Sequence[float]) -> None:
        numbers = np.asarray(vector, dtype=np.float32)
        self._vectors[_key(item)] = numbers.tolist()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as file:
            encoded = base64.b64encode(numbers.tobytes()).decode()
            file.write(json.dumps({"key": _key(item), "vector": encoded}) + "\n")


def _key(item: dict[str, Any]) -> str:
    written = json.dumps([EMBEDDING_MODEL, DIMENSION, item], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(written.encode()).hexdigest()


def book_file(data: Path, kind: str, book: str, name: str) -> Path | None:
    """Small documents keep ``<kind>/<book>.<name>`` in Git, large books ``<kind>/books/…``."""

    nested = Path("books") / f"{book}.{name}" if kind == "positions" else Path("books") / book / name
    choices = (data / kind / f"{book}.{name}", data / kind / nested)
    return next((path for path in choices if path.is_file()), None)


def index_inputs(
    data: Path, books: Sequence[str]
) -> tuple[list[IndexUnit], list[dict[str, Any]], list[str]]:
    """The passages, what is sent to Gemini for each, and the titles of the book parts."""

    registry = SourceRegistry.load(data / "sources" / "documents.json")
    units: list[IndexUnit] = []
    inputs: list[dict[str, Any]] = []
    chunk_files: list[Path] = []
    for book in books:
        unit_file = book_file(data, "processed", book, "retrieval-units.json")
        chunk_file = book_file(data, "processed", book, "chunks.json")
        if unit_file is None or chunk_file is None:
            raise FileNotFoundError(f"{book}: prepare its passages first")
        chunk_files.append(chunk_file)
        title = registry.get(book).title or "none"
        document = RetrievalUnitDocument.model_validate_json(unit_file.read_text(encoding="utf-8"))
        for unit in document.units:
            if not is_url_only_passage(unit.text):
                units.append(IndexUnit.model_validate(unit.model_dump()))
                inputs.append(passage_input(title, unit.text))
    corrections = CorrectionList.load(data / "sources" / "corrections.json")
    corpus = corrections.apply(ParentCorpus.load_many(chunk_files))
    return units, inputs, sorted({section.title for section in find_sections(corpus)})


def build(
    data: Path,
    books: Sequence[str],
    out: Path,
    embedder: Embedder,
    cache: VectorCache,
    batch: int = 20,
    sleeper: Callable[[float], None] = time.sleep,
) -> int:
    units, inputs, titles = index_inputs(data, books)
    wanted = [*(query_input(title) for title in titles), *inputs]
    while waiting := [item for item in wanted if item not in cache]:
        print(f"{len(waiting)} of {len(wanted)} texts to go", flush=True)
        try:
            for item, vector in zip(waiting, embedder.embed(waiting[:batch])):
                cache.add(item, vector)
        except GeminiAnswerError as exc:
            if exc.code == "rate_limit":
                sleeper(BUSY_SECONDS)
                continue
            print(f"Stopped ({exc.code}): {len(waiting)} of {len(wanted)} texts are left.")
            if exc.code == "daily_limit":
                print("Run the same command again tomorrow. What is done is kept.")
            return 1
    vectors = np.array([cache[item] for item in inputs], dtype=np.float32)
    LiveIndex(
        EMBEDDING_MODEL, units, vectors, {title: cache[query_input(title)] for title in titles}
    ).save(out)
    print(f"Saved {len(units)} passages and {len(titles)} part titles in {out}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--books", nargs="+", default=BOOKS)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    load_backend_env()
    gemini = GeminiEmbedder(os.environ.get("GEMINI_API_KEY", ""))
    sys.exit(build(DATA, args.books, args.out, gemini, VectorCache(CACHE)))
