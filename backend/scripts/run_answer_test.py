"""Ask the answer-test questions and save every reply.

Each try costs one Gemini request for the answer and usually one more to check
it. Progress is saved after every answer and finished tries are skipped, so a
run stopped by Gemini's limit continues another day with the same command.

Ask the running app, exactly as a user would:

    python -m scripts.run_answer_test --out data/evaluation/<results>.json

Or save the passages once with ``scripts.prepare_answer_test`` and answer from
that file. The search model is then closed, which this laptop needs, and two
versions of the instructions are compared on the same passages:

    python -m scripts.run_answer_test --prepared data/exports/<file>.json \\
        --tries 3 --workers 3 --out data/evaluation/<results>.json

Real people's questions are a plain list, ``data/private/real-questions.txt``.
Give it to both scripts with ``--questions``, and keep the results in
``data/private`` too: git ignores that folder, and the repository is public.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from app.answers.gemini import GeminiAnswerError, gemini_provider_from_env
from app.answers.schemas import AnswerGenerationRequest
from app.evaluation.gold import GoldQuestion, GoldSet, Origin, Review

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "data" / "evaluation" / "answer-test-2026-12-24.json"
# Registered, but not in the live index yet.
NOT_LIVE = {"haymanote-abew"}
# Marks questions from a plain list: nobody has said yet what a good answer holds.
UNJUDGED = "real-questions"


class LimitReached(RuntimeError):
    """Gemini or the app stopped answering. The message holds no question text."""


def load_questions(path: Path) -> list[GoldQuestion]:
    """A test file, or a plain ``.txt`` list with one question on each line."""

    text = path.read_text(encoding="utf-8-sig")
    if path.suffix != ".txt":
        return GoldSet.model_validate_json(text).questions
    lines = [line.strip() for line in text.splitlines()]
    asked = [line for line in lines if line and not line.startswith("#")]
    return [
        GoldQuestion(
            question_id=f"real-{number:02d}",
            question=question,
            category="direct",
            answerable=True,
            expected_behavior="answer",
            metric_eligible=False,
            review=Review(status="draft_unverified"),
            origin=Origin(set=UNJUDGED, id=str(number)),
        )
        for number, question in enumerate(asked, start=1)
    ]


def automatic_checks(question: GoldQuestion, reply: dict[str, Any]) -> dict[str, Any]:
    """What can be checked without reading: declined or not, and which passages were cited.

    This does not say whether the answer includes the expected points; a reader does.
    """

    cited = {c["parent_chunk_id"] for c in reply["citations"]}
    cited |= {p["citation"]["parent_chunk_id"] for p in reply["points"] if p["citation"]}
    expected = {chunk for evidence in question.evidence for chunk in evidence.chunk_ids}
    as_expected = reply["abstained"] == (question.expected_behavior == "abstain")
    return {
        "declined_as_expected": None if question.origin.set == UNJUDGED else as_expected,
        "cited_expected_passage": bool(cited & expected) if expected else None,
        "unproven_points": sum(p["citation"] is None for p in reply["points"]),
    }


def runnable(question: GoldQuestion) -> bool:
    return not any(e.document_id in NOT_LIVE for e in question.evidence)


def waiting_tries(
    questions: Sequence[GoldQuestion],
    results: Mapping[str, Any],
    tries: int = 1,
    only: Sequence[str] | None = None,
) -> list[tuple[str, GoldQuestion]]:
    """Tries still to ask, as (result key, question).

    The first try keeps the plain question id. Every question gets one try
    before any gets a second, so a run that stops early still covers them all.
    """

    chosen = [q for q in questions if runnable(q) and (only is None or q.question_id in only)]
    keyed = [
        (q.question_id if number == 1 else f"{q.question_id}#{number}", q)
        for number in range(1, tries + 1)
        for q in chosen
    ]
    return [(key, question) for key, question in keyed if key not in results]


def saved_answer(question: GoldQuestion, reply: dict[str, Any]) -> dict[str, Any]:
    saved = {
        "question": question.question,
        "model": reply["model_name"],
        "answer_text": reply["answer_text"],
        "abstained": reply["abstained"],
        "corrected_claims": reply["corrected_claims"],
        "cited": [c["parent_chunk_id"] for c in reply["citations"]],
        "points": [
            [p["text"], p["citation"]["parent_chunk_id"] if p["citation"] else None]
            for p in reply["points"]
        ],
        "checks": automatic_checks(question, reply),
    }
    if reply.get("abstention_code") == "rejected_citations":
        # The app threw away an answer whose sources it could not find in the book.
        saved["refused"] = {
            "named_passages": reply.get("rejected_citation_ids", []),
            "answer_text": reply.get("discarded_answer_text"),
        }
    return saved


def _ask_app(url: str, question: GoldQuestion) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{url}/answers",
        json.dumps({"question": question.question}).encode(),
        {"Content-Type": "application/json"},
    )
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=200) as response:
                reply = json.load(response)
            # A whole book part is about 65,000 tokens, and Gemini also limits tokens a minute.
            time.sleep(18 if reply["points"] else 5)
            return reply
        except urllib.error.HTTPError as exc:
            if attempt:
                raise LimitReached(f"HTTP {exc.code}") from exc
            time.sleep(60)
    raise LimitReached("no reply")


def _ask_gemini(prepared: Mapping[str, Any], question: GoldQuestion) -> dict[str, Any]:
    request = AnswerGenerationRequest.model_validate(prepared[question.question_id])
    for attempt in range(3):
        try:
            return gemini_provider_from_env().generate(request).model_dump()
        except GeminiAnswerError as exc:
            if exc.code != "rate_limit" or attempt == 2:
                raise LimitReached(exc.code) from exc
            time.sleep(35)
    raise LimitReached("no reply")


def run(
    waiting: Sequence[tuple[str, GoldQuestion]],
    ask: Callable[[GoldQuestion], dict[str, Any]],
    save: Callable[[str, dict[str, Any]], None],
    workers: int,
) -> list[str]:
    """Ask every waiting try and save each reply. Returns why any were not answered."""

    problems: list[str] = []
    lock = threading.Lock()

    def one(item: tuple[str, GoldQuestion]) -> None:
        key, question = item
        if problems:
            return
        try:
            reply = ask(question)
        except LimitReached as exc:
            problems.append(f"{key}: {exc}")
            return
        with lock:
            save(key, saved_answer(question, reply))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, waiting))
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--questions", type=Path, default=QUESTIONS)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--prepared", type=Path, help="passages saved by prepare_answer_test")
    parser.add_argument("--tries", type=int, default=1, help="times to ask each question")
    parser.add_argument("--only", nargs="+", help="question ids to ask")
    parser.add_argument("--limit", type=int, default=None, help="most tries to ask now")
    parser.add_argument("--workers", type=int, default=1, help="only with --prepared")
    args = parser.parse_args()

    questions = load_questions(args.questions)
    results: dict[str, Any] = (
        json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {}
    )
    if args.prepared:
        prepared = json.loads(args.prepared.read_text(encoding="utf-8"))
        ask, workers = (lambda q: _ask_gemini(prepared, q)), args.workers
    else:
        ask, workers = (lambda q: _ask_app(args.url, q)), 1

    def save(key: str, answer: dict[str, Any]) -> None:
        results[key] = answer
        args.out.write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(key, answer["checks"], flush=True)

    waiting = waiting_tries(questions, results, args.tries, args.only)
    problems = run(waiting[: args.limit], ask, save, workers)
    left = len(waiting_tries(questions, results, args.tries, args.only))
    print(f"{len(results)} saved, {left} left")
    if problems:
        print("Stopped. Run the same command later to continue.", *problems, sep="\n")


if __name__ == "__main__":
    main()
