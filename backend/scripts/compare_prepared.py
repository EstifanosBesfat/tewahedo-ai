"""Compare two searches by what Gemini would read for each test question.

From backend/, with two files made by scripts.prepare_answer_test:
    .venv/Scripts/python.exe -m scripts.compare_prepared OLD.json NEW.json [QUESTIONS.json]

It asks Gemini nothing. A question counts as covered when every passage that
its key facts need is among the passages sent.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any

from app.evaluation.gold import GoldQuestion
from scripts.run_answer_test import QUESTIONS, load_questions

_SENT = ("passages", "more_passages", "nearby", "section")


def needed(question: GoldQuestion) -> set[str]:
    return {chunk for item in question.evidence for chunk in item.chunk_ids}


def found(request: Mapping[str, Any], question: GoldQuestion) -> tuple[int | None, float]:
    """The place of the first right passage among the best five, and the share of all that is sent."""

    wanted = needed(question)
    best = [passage["parent_chunk_id"] for passage in request["passages"]]
    place = next((number for number, item in enumerate(best, start=1) if item in wanted), None)
    sent = {passage["parent_chunk_id"] for part in _SENT for passage in request.get(part) or []}
    return place, len(wanted & sent) / len(wanted)


def compare(
    questions: Sequence[GoldQuestion],
    old: Mapping[str, Any],
    new: Mapping[str, Any],
    skip: Collection[str] = (),
) -> list[str]:
    asked = [q for q in questions if needed(q) and q.question_id in old and q.question_id in new]
    kept = [q for q in asked if not needed(q) & set(skip)]
    lines = [f"{len(kept)} questions, {len(asked) - len(kept)} left out"]
    rows = {name: [found(r[q.question_id], q) for q in kept] for name, r in (("old", old), ("new", new))}
    for name, results in rows.items():
        lines.append(
            f"{name}: right passage first {sum(p == 1 for p, _ in results)}, "
            f"in the best five {sum(p is not None for p, _ in results)}, "
            f"everything needed is sent {sum(share == 1 for _, share in results)}, "
            f"average share sent {sum(share for _, share in results) / max(1, len(results)):.2f}"
        )
    for question, before, after in zip(kept, rows["old"], rows["new"], strict=True):
        if before[1] != after[1]:
            lines.append(f"  {question.question_id}: sent {before[1]:.2f} -> {after[1]:.2f}")
    return lines


if __name__ == "__main__":
    files = [json.loads(Path(name).read_text(encoding="utf-8")) for name in sys.argv[1:3]]
    test = Path(sys.argv[3]) if len(sys.argv) > 3 else QUESTIONS
    print("\n".join(compare(load_questions(test), *files)))
