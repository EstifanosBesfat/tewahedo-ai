"""Ask the 20 review questions through the running API and keep the sources.

Usage: python -m scripts.answer_review_api OUTPUT.json
Answers already saved in OUTPUT.json are kept, so an interrupted run resumes.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = BACKEND_ROOT / "data" / "evaluation" / "manual-review-questions-20.json"
API = "http://127.0.0.1:8000/answers"
PAUSE_SECONDS = 13
ATTEMPTS = 3


def ask(question: str) -> dict[str, object]:
    request = urllib.request.Request(
        API,
        data=json.dumps({"question": question}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return {"answer": json.loads(response.read())}
    except urllib.error.HTTPError as exc:
        return {"error": json.loads(exc.read())["detail"]}


def main(output: Path) -> None:
    saved = json.loads(output.read_text(encoding="utf-8")) if output.is_file() else {}
    for item in json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]:
        question_id = item["question_id"]
        if "answer" in saved.get(question_id, {}):
            continue
        for attempt in range(ATTEMPTS):
            row = ask(item["question"].strip())
            time.sleep(PAUSE_SECONDS * (attempt + 1))
            if "answer" in row:
                break
        saved[question_id] = {"question": item["question"], **row}
        output.write_text(json.dumps(saved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(question_id, "ok" if "answer" in row else row["error"]["code"], flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
