# Highlighted Sources Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show up to 3 relevant sources with the exact quoted lines marked in text and on the page.

**Architecture:** Gemini returns ordered sources with quotes. The backend maps each quote to stored
text, then to word boxes recorded by OCR. The API returns boxes as page fractions; the browser draws
them over a plain page image.

**Tech Stack:** FastAPI, pydantic, PyMuPDF, pytest, React, Tailwind. No new dependencies.

**Spec:** docs/superpowers/specs/2026-12-19-highlighted-sources-design.md

## Global Constraints
- Stored text, chunks and vector index do not change. Groq behavior does not change.
- Levels are only `high` and `medium`; at most 3 sources.
- No question text in URLs or logs.

## Review Focus
- Gemini corrects an OCR letter in its quote: the stored wording is shown (Task 1).
- A quote crosses a page break: both pages get boxes (Task 2).
- All quotes are invented: the answer abstains (Task 3).
- Two overlapping chunks give the same quote: one source is shown (Task 3).
- A book has no position file, or it is stale: page shown with no boxes (Task 2, Task 4).

### Task 1: Find a quote in text — `app/answers/quotes.py`, `tests/test_quotes.py`
Produces `find_span(needle: str, haystack: str) -> tuple[int, int] | None` (offsets into haystack).
- [ ] Tests: exact; different spaces/punctuation; one changed letter; invented; under 8 letters
- [ ] Implement: exact on letters only, then semi-global edit distance up to 15%

### Task 2: Word positions — `scripts/record_positions.py`, `app/sources/positions.py`, `tests/test_positions.py`
Produces `PositionStore(directory)`, `.locate(document_id, sha256, pages, quote) -> dict[int, list[Box]]`,
`Box = tuple[float, float, float, float]` as fractions (left, top, right, bottom), one box per line.
- [ ] Tests: one line, two lines, page break, missing file, wrong hash, quote absent
- [ ] Implement; commit the three position files

### Task 3: Ranked sources — `schemas.py`, `citations.py`, `providers.py`, `gemini.py`
Produces `DraftSource(parent_chunk_id, relevance, quotes)`, `AnswerDraft.sources`,
`Citation.relevance`, `Citation.quotes`.
- [ ] Tests: order, low dropped, invented quote dropped, all invented abstains, duplicates, cap of 3
- [ ] Implement; Gemini gets its own source instructions and schema

### Task 4: API — `app/main.py`
Citation gains `relevance`, `quotes`, `page_views: [{page, image_url, boxes}]`.
`GET /documents/{id}/pages/{n}/image` returns a PNG; 404 for an unknown page, 409 for a changed PDF.
- [ ] Tests, then implement

### Task 5: Screen — `frontend/src/Sources.tsx`, `api.ts`, `App.tsx`
- [ ] Ranked cards, marked quotes, page picture with yellow boxes, note when not located
- [ ] `npm run build`

### Task 6: Check
- [ ] Full tests; locate rate over stored sentences; 20 review questions through the running API
  compared with 2026-11-07; look at it in the browser; update the roadmap
