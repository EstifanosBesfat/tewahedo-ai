"""Save what the search finds for every test question, then close the search model.

``scripts.run_answer_test --prepared`` answers from this file. The search model
takes over 2 GB of memory, so do not run this while the app is running.

    python -m scripts.prepare_answer_test --out data/exports/<file>.json

The file holds book text, so keep it in ``data/exports``, which git ignores.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.answers.live import build_request, vector_store_path
from app.evaluation.gold import GoldSet
from scripts.run_answer_test import QUESTIONS, runnable


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--questions", type=Path, default=QUESTIONS)
    args = parser.parse_args()

    gold = GoldSet.model_validate_json(args.questions.read_text(encoding="utf-8"))
    prepared = {
        question.question_id: build_request(question.question).model_dump()
        for question in gold.questions
        if runnable(question)
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(prepared, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(prepared)} questions prepared from {vector_store_path().name}")


if __name__ == "__main__":
    main()
