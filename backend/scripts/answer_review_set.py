"""Ask Gemini the 20 review questions through the live retrieval path.

This uses the same functions as scripts/answer_question.py: BGE-M3 search
over the local vector store, then Gemini Flash. It writes the model's
answer_text. It does not print the API key and does not replace the
question file.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.answers.gemini import GeminiAnswerError, GeminiConfigError, gemini_provider_from_env
from app.answers.passages import ParentCorpus, passages_from_search_results
from app.answers.schemas import AnswerGenerationRequest
from app.retrieval.runtime import create_bge_m3_service

QUESTIONS_PATH = BACKEND_ROOT / "data" / "evaluation" / "manual-review-questions-20.json"
PROCESSED = BACKEND_ROOT / "data" / "processed"
CORPUS_PATHS = [
    PROCESSED / "10commandments.chunks.json",
    PROCESSED / "meron.chunks.json",
    PROCESSED / "halewotegziabher.chunks.json",
]
OUTPUT_JSON = BACKEND_ROOT / "data" / "evaluation" / "manual-review-questions-20-gemini.json"
OUTPUT_REPORT = BACKEND_ROOT / "data" / "evaluation" / "manual-review-questions-20-gemini-report.md"
PAUSE_SECONDS = 60


def _load_questions(path: Path) -> list[dict[str, object]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    questions = payload["questions"]
    if not isinstance(questions, list) or len(questions) != 20:
        raise SystemExit(f"{path} does not contain 20 questions")
    return questions


def _citation_rows(answer) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for citation in answer.citations:
        rows.append(
            {
                "parent_chunk_id": citation.parent_chunk_id,
                "document_id": citation.document_id,
                "source_filename": citation.source_filename,
                "page_start": citation.page_start,
                "page_end": citation.page_end,
                "role": citation.role,
            }
        )
    return rows


def _write_report(payload: dict[str, object]) -> None:
    lines = [
        "# የጌሚኒ ቀጥተኛ መልሶች",
        "",
        "እነዚህ መልሶች ሞዴሉ ከቬክተር መዝገቡ ባገኛቸው ምንጮች ላይ የመለሳቸው ናቸው። የተጠበቀ መልስ አልተቀላቀለባቸውም።",
        "",
        f"- ሞዴል፦ `{payload['model']}`",
        f"- የቬክተር መዝገብ፦ `{payload['vector_store']}`",
        f"- የተጫነው የወላጅ ጽሑፍ፦ `{payload['corpus']}`",
        f"- ጥያቄዎች፦ {payload['question_count']}",
        f"- የተሳኩ ጥሪዎች፦ {payload['succeeded']}",
        f"- ስህተቶች፦ {payload['errors']}",
        "",
    ]
    for row in payload["answers"]:
        lines.append(f"## {row['question_id']}")
        lines.append("")
        lines.append(f"ዓይነት፦ {row['category']}")
        lines.append("")
        lines.append(f"ጥያቄ፦ {row['question']}")
        lines.append("")
        if row["error_code"]:
            lines.append(f"ስህተት፦ `{row['error_code']}` {row['error_message']}")
            lines.append("")
            continue
        lines.append(f"መልስ አልሰጠም፦ {row['abstained']}")
        if row["abstention_code"] and row["abstention_code"] != "none":
            lines.append(f"ምክንያት፦ `{row['abstention_code']}`")
        lines.append("")
        lines.append(row["answer_text"])
        lines.append("")
        if row["citations"]:
            lines.append("ጥቅሶች፦")
            lines.append("")
            for citation in row["citations"]:
                lines.append(
                    f"- `{citation['parent_chunk_id']}` "
                    f"{citation['source_filename']} "
                    f"ገጽ {citation['page_start']}–{citation['page_end']} "
                    f"({citation['role']})"
                )
            lines.append("")
    OUTPUT_REPORT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    questions = _load_questions(QUESTIONS_PATH)
    try:
        provider = gemini_provider_from_env()
    except GeminiConfigError as exc:
        raise SystemExit(f"{exc.code}: {exc}") from exc
    corpus = ParentCorpus.load_many(CORPUS_PATHS)
    service = create_bge_m3_service()
    saved_by_id: dict[str, dict[str, object]] = {}
    if OUTPUT_JSON.is_file():
        previous = json.loads(OUTPUT_JSON.read_text(encoding="utf-8"))
        for row in previous.get("answers", []):
            if row.get("answer_text"):
                saved_by_id[str(row["question_id"])] = row
    answers: list[dict[str, object]] = []
    payload: dict[str, object] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider": "gemini",
        "model": provider.model_name,
        "vector_store": "backend/data/vectorstore/bge-m3-units",
        "corpus": ", ".join(
            f"backend/data/processed/{path.name}" for path in CORPUS_PATHS
        ),
        "question_file": "backend/data/evaluation/manual-review-questions-20.json",
        "question_count": len(questions),
        "succeeded": 0,
        "errors": 0,
        "answers": answers,
    }
    for index, item in enumerate(questions, start=1):
        question_id = str(item["question_id"])
        question = str(item["question"]).strip()
        saved = saved_by_id.get(question_id)
        if saved is not None:
            answers.append(saved)
            payload["succeeded"] = int(payload["succeeded"]) + 1
            print(f"[{index}/20] {question_id} kept", flush=True)
            continue
        print(f"[{index}/20] {question_id}", flush=True)
        time.sleep(PAUSE_SECONDS)
        row: dict[str, object] = {
            "question_id": question_id,
            "category": item["category"],
            "question": question,
            "answer_text": None,
            "abstained": None,
            "abstention_code": None,
            "citations": [],
            "error_code": None,
            "error_message": None,
        }
        passages = passages_from_search_results(service.search(question, top_k=20), corpus)
        try:
            answer = provider.generate(
                AnswerGenerationRequest(
                    question_id=question_id,
                    question=question,
                    language="am",
                    passages=passages,
                )
            )
        except GeminiAnswerError as exc:
            row["error_code"] = exc.code
            row["error_message"] = str(exc)
            payload["errors"] = int(payload["errors"]) + 1
            print(f"error {exc.code}", flush=True)
        else:
            row["answer_text"] = answer.answer_text
            row["abstained"] = answer.abstained
            row["abstention_code"] = answer.abstention_code
            row["citations"] = _citation_rows(answer)
            payload["succeeded"] = int(payload["succeeded"]) + 1
            payload["model"] = answer.model_name or provider.model_name
            print(f"abstained {answer.abstained}", flush=True)
        answers.append(row)
        OUTPUT_JSON.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        _write_report(payload)
    print(f"wrote {OUTPUT_JSON}")
    print(f"wrote {OUTPUT_REPORT}")
    print(f"model {payload['model']}")
    print(f"succeeded {payload['succeeded']} errors {payload['errors']}")


if __name__ == "__main__":
    main()
