"""List gold-v4 quotes that are not found verbatim in their evidence chunks.

Writes data/evaluation/gold-v4-quote-issues.md with, for each quote, the
closest passage in the cited chunks, so a reviewer can decide whether the
quote was lightly corrected (spelling) or points at the wrong place.

Usage, from backend/:
    .\\.venv\\Scripts\\python.exe scripts\\report_quote_issues.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.evaluation.gold import GoldSet, closest_passage, verify_quotes  # noqa: E402

DATA = BACKEND_ROOT / "data"


def all_chunk_texts() -> dict[str, str]:
    texts: dict[str, str] = {}
    paths = list((DATA / "processed").glob("*.chunks.json")) + list(
        (DATA / "processed" / "books").glob("*/chunks.json")
    )
    for path in paths:
        for chunk in json.loads(path.read_text(encoding="utf-8"))["chunks"]:
            texts[chunk["chunk_id"]] = chunk["text"]
    return texts


def main() -> int:
    gold = GoldSet.model_validate_json((DATA / "evaluation" / "gold-v4.json").read_text(encoding="utf-8"))
    texts = all_chunk_texts()
    problems = verify_quotes(gold, texts)
    by_id = {question.question_id: question for question in gold.questions}
    lines = [
        "# gold-v4 quotes not found verbatim",
        "",
        "Each quote below is not an exact (space-insensitive) match in its cited chunks. "
        "The closest passage is shown so a reviewer can decide: light spelling correction "
        "(keep, or copy the source spelling), wrong place (fix the chunk ids), or wrong quote.",
        "",
        "Verified questions are listed first. Nothing here was changed automatically.",
        "",
    ]
    ordered = sorted(problems, key=lambda qid: (by_id[qid].review.status != "verified", qid))
    for question_id in ordered:
        question = by_id[question_id]
        lines += [f"## {question_id} ({question.review.status})", "", f"Question: {question.question}", ""]
        for evidence in question.evidence:
            for quote in problems[question_id]:
                if quote not in evidence.quotes:
                    continue
                best = (0.0, "", "")
                for chunk_id in evidence.chunk_ids:
                    for fragment in [part for part in quote.split("…") if part.strip()] or [quote]:
                        ratio, snippet = closest_passage(fragment, texts.get(chunk_id, ""))
                        if ratio > best[0] or (ratio == best[0] and not best[1]):
                            best = (ratio, snippet, chunk_id)
                lines += [
                    f"- Quote: «{quote}»",
                    f"- Closest in `{best[2]}` (similarity {best[0]:.2f}): «{best[1]}»",
                    "",
                ]
    out = DATA / "evaluation" / "gold-v4-quote-issues.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    verified = [qid for qid in problems if by_id[qid].review.status == "verified"]
    print(json.dumps({"questions_with_issues": len(problems), "verified_with_issues": verified}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
