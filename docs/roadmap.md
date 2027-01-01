# Tewahedo AI — Roadmap

Agreed 2026-12-17 after a full repository audit. Each milestone follows the same loop:
problem → frozen baseline → failing test or eval → smallest change → regression test →
before/after numbers → keep, revise, or revert.

## Product decisions (owner: project lead)

| Topic | Decision |
|---|---|
| Conflicting sources | Show every position, each labeled with its source. The system never picks a winner. |
| Partial evidence | Answer what the sources support, with citations, then state clearly what the sources do not say. |
| Citations | "Used" list: one entry per claim, with a verified quote and a PDF link. "Related" list: retrieved but unused passages, ranked by a reranker. Relevance is shown as levels (high/medium), not percentages, until calibrated. Changed 2026-12-19: Gemini orders up to 3 used sources for now, and a source that does not directly help answer the question is left out. |
| Source rights | Sources are public on Ethiopian websites and Telegram. Store the source URL and publisher for every document. Ask publishers before a public launch. |
| Reviewer | The project lead verifies gold answers now. Priests later. Every review records `reviewed_by` and a date. |
| Priest answers | Collected into a dedicated "answered questions" book with numbered editions. The priest's name is shown if they agree, otherwise "anonymous clergy". |
| Articles by approved writers | Decided 2026-12-26: a second church teacher, never the writer, approves every article before readers can see it. There are no exceptions. The article records who approved it and when. |
| Purpose, and personal questions | Decided 2026-12-26: the app answers what the Tewahedo church teaches and shows the evidence, so readers see that the teaching is not from an AI. Questions about a person's own sin or marriage are answered the same way. The app never sends a message to a confessor, and never sends a reader to one instead of answering. |
| AI output | Model answers never become sources. Only human-approved text is indexed. |
| OCR text | Three layers: raw OCR (never edited, keeps line boxes), a correction patch file (page, line, old → new, reviewer, date), and normalized search-only text. Users see and cite corrected text. |
| Ge'ez | Never translated freely by the LLM. Use the book's own Amharic translation when it has one, otherwise show the Ge'ez quote as it is. |
| Users | Accounts with stored question history plus an incognito mode that stores nothing. Incognito questions do not reach the unanswered-question queue. Admin login can wait; the lead is the only admin. |
| LLM | Gemini for now, behind the existing provider interface. |
| Interface | Amharic. |
| Scale | About 500 books. Most are scanned or have uncopyable text, so OCR is the normal path. |

## Findings that shape the plan

1. The corpus is 3 short pamphlets (52 PDF pages), 99.5% OCR, mostly website printouts.
2. OCR misspells «እግዚአብሔር» as «አግዚአብሔር» (54 times in 10commandments; the only form in meron and halewotegziabher). Some evaluation questions copy the OCR spelling.
3. Citations point to a whole parent chunk (900–1200 characters). OCR line boxes are computed and then discarded, so the PDF cannot be highlighted.
4. `data/extracted/halewotegziabher.json` predates the current extractor; its chunks were made from an extraction that is not in the repo.
5. The retrieval baseline (Recall@1/3/5 = 12/14, 14/14, 14/14; MRR@5 0.917) recomputes from the frozen rankings. It was measured on the 182-unit index; the live index has 197 units.
6. **New book «ሙሉው ሃይማኖተ አበው» (598 scanned pages).** Each page has two columns: Ge'ez on the left, its Amharic translation on the right. It has numbered paragraphs, printed Ethiopic page numbers, and chapter/section headings. The current OCR sorts lines across the whole page, so Ge'ez and Amharic lines are interleaved. OCR takes about 8 s per page on the laptop.
7. Embedding on the laptop CPU took about 5 s per unit. 500 books would take hundreds of hours, so batch work needs a free GPU (Kaggle or Colab).

## Milestones

## Status (2026-12-18)

| Milestone | State | Where |
|---|---|---|
| M0 Stabilize | Done | branch `m0-stabilize` |
| M1a Column-aware OCR | Done | branch `m1-ingestion` |
| M1b Source registry, provenance tests | Done; printed-page anchors need a person | `data/sources/documents.json` |
| M1c Book OCR + Ge'ez/Amharic pairing | Done; full-book run and review pending | `scripts/extract_book.py`, `scripts/pair_book.py` |
| M1d Passages → chunks → candidate index | Built: 2,545 units (197 live + 2,348 new); evaluated; not live yet | `scripts/build_book_units.py`, `scripts/build_candidate_index.py` |
| Three text layers (corrections, search text) | Not started | moves to M3 |
| M2 Gold evaluation v4 | Schema, merge, quote checks done; human review of drafts pending | `data/evaluation/gold-v4.json`, `gold-v4-quote-issues.md` |
| M4/M5 (part) Highlighted, ranked sources | Verified quotes, up to 3 sources, highlighted page pictures done; claim-level citations, full PDF viewer and the rest of the Amharic UI pending | `docs/superpowers/specs/2026-12-19-highlighted-sources-design.md`, `scripts/record_positions.py` |
| Whole-section answers for list questions | Live; only for books with «ክፍል» part headings (today የንስሐ ሕይወት) | `app/answers/sections.py`, `docs/superpowers/specs/2026-12-22-whole-section-answers-design.md` |
| Word matches beside the meaning search | Live; adds up to 3 passages for Gemini | `app/retrieval/words.py`, `docs/superpowers/specs/2026-12-22-word-matches-design.md` |
| M6 (part) GPU embedding route | Export/import with spot check done | `docs/gpu-embedding.md` |

Candidate index (2026-12-18), `data/vectorstore/bge-m3-candidate`:
- Existing 14 approved questions: Recall@1/3/5 12/14/14, MRR@5 0.917, no rank changes; nDCG@5 0.817 → 0.801.
- New book, 7 draft questions with one labelled passage each: 2/7 in the top 5. Reading the misses shows other passages that answer the same question (the book repeats its teaching), so one label per question undercounts. Proper labels need pooled judging: `data/evaluation/haymanote-abew-pooled-review.md`.
- To try it live: set `TEWAHEDO_VECTOR_STORE=data/vectorstore/bge-m3-candidate` before starting the API. The default is unchanged.

Test index with 7 books (2026-12-22), adding የንስሐ ሕይወት, ሰማዕትነት አያምልጣችሁ and the ጸሎት slides (3,322 units):
- Existing 14 approved questions: Recall@1/3/5 12/14/14, MRR@5 0.917, no rank changes; nDCG@5 0.799.
- 10 draft questions for the new books: 6/10 at rank 1, 9/10 in the top 3. The miss (abortion) is mentioned in only a few lines of a long sermon. File: `data/evaluation/new-books-draft-questions-2026-12-22.json` (unreviewed).
- OCR median confidence: የንስሐ ሕይወት 91%, ሰማዕትነት 87%; the slides use their own digital text.
- ሰማዕትነት's PDF has no image for 9 scans (printed pages 132-135 and 140-153); a better copy would fill the gap.
- Both scanned books are marked 'All Rights Reserved': ask permission before a public launch.
- The live index is unchanged.

6-book index (2026-12-22), `data/vectorstore/bge-m3-6-books`: the test index without ሃይማኖተ አበው (974 units, vectors copied, not re-embedded).
- 14 approved questions: Recall@1/3/5 12/14/14, MRR@5 0.917, nDCG@5 0.799, no rank changes. Same as the 7-book index.
- 10 draft questions for the three new books: Recall@1/3/5 7/10/10, identical ranks to the 7-book index. The questions were written from the passages, so these numbers are optimistic.
- **Live since 2026-12-22** (project lead's decision). To go back, set `TEWAHEDO_VECTOR_STORE=data/vectorstore/bge-m3-units` before starting the API. Evaluation scripts still default to `bge-m3-units`.

Waiting on the project lead:
1. Read `data/extracted/samples/haymanote-abew.layout-sample-review.md` and `.pairing-review.md` next to the PDF; confirm columns and pairs.
2. Enter printed page anchors for ሃይማኖተ አበው in `data/sources/documents.json` (a few pages where the printed number is clearly readable, including where numbering restarts).
3. Review `data/evaluation/gold-v4-quote-issues.md` and the draft questions in `gold-v4.json` (set-20 and `hab-draft-*`); mark each verified, corrected, or rejected.
4. Mark the pooled review (`haymanote-abew-pooled-review.md`): yes / partly / no for each passage.
5. Decided 2026-12-22: the 6-book index is live. ሃይማኖተ አበው stays set aside.
6. Optional: run the GPU notebook in `docs/gpu-embedding.md` to finish embedding the book in minutes.

Lessons from M1 that change later milestones:
- Tesseract `amh` misreads Ethiopic numerals («፳፰» → «፳፳»). Printed page numbers and paragraph numbers cannot come from OCR; page numbers come from human-entered anchors, and pairing uses row position instead of numbers.
- Scans are tilted; layout rules must use a local margin, not one per page.
- The chunker adds a space where it rejoins sentences. Quote checks (M4) and PDF highlighting (M5) must compare text with whitespace removed.
- Amharic lines in the scan often break mid-word. Joining lines blindly merges real word pairs, so wrap repair needs its own measured experiment.
- Large per-book outputs (OCR pages, passages, chunks, units) are git-ignored and rebuilt from the PDF; the registry, layout file, code, and review packets are tracked.

### M0 — Stabilize
- Commit the uncommitted API, live-answer module, frontend, and route tests.
- Keep new raw PDFs out of git; track them with a manifest instead (M1).
- Structured logging for requests, retrieval, and the LLM call. Never log keys.
- Load the retrieval model and corpus at server startup in the background; `/health` reports `loading`, `ready`, or `failed`.
- Freeze a new baseline on the 197-unit index.
- Accept: tests green; `/health` reports readiness; baseline file with hashes.

### M1 — Provenance and layout-aware ingestion
- Source registry `documents.json`: id, title, author/institution, publisher, source URL, SHA-256, page count, page-label map (PDF index → printed page, or null), authority category.
- Column detection: OCR each column separately; never mix columns.
- Tag each column's language (Ge'ez or Amharic) and keep the left/right pairing by paragraph number.
- Persist OCR line boxes and per-unit character offsets.
- Read printed page numbers and chapter/section headings where present; never invent them.
- Three text layers (raw, corrections, normalized search text).
- Done on 1 January 2027: halewotegziabher was read again, from the typed letters in its PDF.
- Accept: integrity tests prove every chunk resolves to a registered PDF hash, a page, and text that appears on that page; no chunk mixes columns.

### M2 — Gold evaluation v4
- One schema: question, key facts, verified document/unit/page/quote, category, answerable, expected behavior.
- Categories: direct, paraphrased, conceptual, spelling variant, Ge'ez, partial, conflicting, follow-up, out of scope.
- Retrieval metrics: Recall@K, MRR, nDCG@5 per book and category.
- Answer checks without an LLM judge: quote validity, citation precision and recall, abstention accuracy, plus a human key-fact rubric.
- Temperature 0 and cached model responses so regression runs are offline and repeatable.

### M3 — Amharic normalization (experiment)
- Normalize letters that sound alike (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ, ጸ/ፀ) in the search layer only.
- Must not damage Ge'ez words.
- Keep only if spelling-variant recall improves and the official set holds.

### M4 — Verified claim-level citations
- Structured output: claims, each with a cited unit and an exact quote.
- The backend rejects quotes that are not exact substrings.
- Partial answers list what is missing; conflicting sources are shown side by side.

### M5 — Amharic UI and PDF viewer
- All interface text in Amharic.
- Document endpoint plus PDF.js: open the cited page and highlight the quoted lines.
- "Used" and "related" source lists.

### M6 — Scale ingestion
- Batch OCR and embedding on a free GPU notebook; the laptop serves queries.
- Move to Postgres + pgvector only after M2 shows no loss against Chroma.

### M7 — Reranker
- Rerank the top 20 units (for example `bge-reranker-v2-m3`) to order the related list.
- Keep only if it beats the frozen baseline.

### M8 — Accounts, history, incognito

### M9 — Unanswered-question loop
- Queue abstentions and partial answers, then priest answers, then the answered-questions book, then index it and add the questions to the gold set.
- Added by the project lead, 2026-12-26: approved writers can also write an article about one topic or question, for questions
  that need interpretation. An answer that uses the article sends the reader to what that writer wrote.
- Fixed rule: every article needs a second church teacher's approval first (see "Product decisions").
- Suggested by Claude, not yet confirmed by the lead:
  - Show "from the books" and "explained by <writer>" as two separate parts, and never mix them.
  - Show the writer's own words with a link to the whole article. Gemini chooses the article but does not rewrite it.
  - Writers name their sources (Bible, church fathers, books) and do not submit AI text.
  - Keep every version with its date. An article can be withdrawn, and writers who disagree are both shown.

### M10 — Admin upload
- Upload, then OCR, then a review screen (quality, metadata), then approve, then index. Nothing goes live without approval.
- Added by the project lead, 2026-12-26: the review screen shows the page picture beside the scanned text, and a person who knows
  the book corrects it. The uploader can choose to review every page before the final approval.
- Suggested by Claude, not yet confirmed by the lead:
  - The computer lists suspicious places first: where a second reading of the page picture differs, and at holy names, numbers
    and "not". The scanner's own confidence is not enough: it was 95.5% sure of "taken from the Father" where the page has "born of".
  - Every book needs at least the suspicious places and a sample of pages checked. A poor sample means every page is reviewed.
  - Corrections match the printed page and never improve it. A change to a holy name or a teaching needs a second person.
  - Work is saved page by page, and the book shows how much of it was reviewed and by whom.
  - A correction must also reach the search text. Today it only changes what Gemini reads.

### M11 — Follow-up questions
- Rewrite a follow-up into a standalone question, show the rewrite, and retrieve from it. Previous answers are never used as evidence.
