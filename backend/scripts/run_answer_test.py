"""Ask the running app the answer-test questions and save every reply.

Each question costs one Gemini request. Progress is saved after every answer
and finished questions are skipped, so a run stopped by Gemini's limit
continues another day with the same command:

    python -m scripts.run_answer_test --out data/evaluation/<results>.json
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from app.evaluation.gold import GoldQuestion, GoldSet

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "data" / "evaluation" / "answer-test-2026-12-24.json"
# Registered, but not in the live index yet.
NOT_LIVE = {"haymanote-abew"}


def automatic_checks(question: GoldQuestion, reply: dict[str, Any]) -> dict[str, Any]:
    """What can be checked without reading: declined or not, and which passages were cited.

    This does not say whether the answer includes the expected points; a reader does.
    """

    cited = {c["parent_chunk_id"] for c in reply["citations"]}
    cited |= {p["citation"]["parent_chunk_id"] for p in reply["points"] if p["citation"]}
    expected = {chunk for evidence in question.evidence for chunk in evidence.chunk_ids}
    return {
        "declined_as_expected": reply["abstained"] == (question.expected_behavior == "abstain"),
        "cited_expected_passage": bool(cited & expected) if expected else None,
        "unproven_points": sum(p["citation"] is None for p in reply["points"]),
    }


def runnable(question: GoldQuestion) -> bool:
    return not any(e.document_id in NOT_LIVE for e in question.evidence)


def _ask(url: str, text: str) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{url}/answers",
        json.dumps({"question": text}).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=200) as response:
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--limit", type=int, default=None, help="most questions to ask now")
    args = parser.parse_args()

    gold = GoldSet.model_validate_json(QUESTIONS.read_text(encoding="utf-8"))
    results: dict[str, Any] = (
        json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {}
    )
    waiting = [q for q in gold.questions if runnable(q) and q.question_id not in results]
    for question in waiting[: args.limit]:
        for attempt in range(2):
            try:
                reply = _ask(args.url, question.question)
                break
            except urllib.error.HTTPError as exc:
                print(question.question_id, "HTTP", exc.code, flush=True)
                if attempt:
                    print("Stopped. Run the same command later to continue.")
                    return
                time.sleep(60)
        results[question.question_id] = {
            "question": question.question,
            "model": reply["model_name"],
            "answer_text": reply["answer_text"],
            "abstained": reply["abstained"],
            "cited": [c["parent_chunk_id"] for c in reply["citations"]],
            "points": [
                [p["text"], p["citation"]["parent_chunk_id"] if p["citation"] else None]
                for p in reply["points"]
            ],
            "checks": automatic_checks(question, reply),
        }
        args.out.write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(question.question_id, results[question.question_id]["checks"], flush=True)
        # A whole book part is about 65,000 tokens, and Gemini also limits tokens a minute.
        time.sleep(18 if reply["points"] else 5)
    left = sum(runnable(q) and q.question_id not in results for q in gold.questions)
    print(f"{len(results)} saved, {left} left")


if __name__ == "__main__":
    main()
