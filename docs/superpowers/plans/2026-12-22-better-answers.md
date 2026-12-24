# Better answers: plan (2026-12-22)

The project lead asked for steps 1 and 2 ("Work on both"), then asked for the plan to continue in the
cloud, along with other useful improvements.

Only on the lead's PC (git-ignored): the live index, the text and page positions of the three new
books, their PDFs, and the Gemini key. The cloud can write code and run tests that use fake replies
or the three small tracked books. It cannot check live answers.

| Step | Cloud | Needs the PC |
|---|---|---|
| 1. Right page: send Gemini the top 8 passages by meaning and the top 8 by words | code, tests | live check |
| 2. Every reason: for "why" and benefit questions, list each reason in its own field, first in the schema, before the answer | code, tests | does Gemini really give every reason? |
| 3. A source for every point, not only the first 3 | code, tests, page | live check on the ንስሐ list |
| 4. Answer test: about 40 questions with required points, one command | script, draft format | the run itself; the lead reviews the questions |
| 5. Clear Amharic messages: Google busy, daily limit, nothing found | code, tests, page | none |
| 6. Chapters without «ክፍል» headings, then more books | only on the tracked books | the rest |

## Measured on 22 December
- Right page included, for 24 reworded questions: 16 with today's 3 + 3 passages, 20 with 8 + 8 (about
  14 after duplicates). Unseen half: 10, then 12 of 12. All 18 older questions kept their page.
  Questions: `backend/data/evaluation/reworded-draft-questions-2026-12-22.json` (unreviewed).
- Adding the neighbours of each passage (about 34) found one more page, but was no clearly better in
  the 7 questions compared with Gemini. Not chosen.
- A sentence asking for every reason did not work: «ኃጢአትን ለንስሐ አባት መናዘዝ ለምን አስፈለገ?» still
  leaves out that the priest is የእግዚአብሔር እንደራሴ (yeniseha-hiywet chunk 0193).
- Key order in the reply schema matters. With `points` last, Gemini gave 1 point; first, all 12.

## Status on 24 December
- **Step 1: done, checked live.** 8 + 8 passages. Questions that send a whole book part keep 3 + 3.
- **Step 2: better, not finished.** For "why" and benefit questions, Gemini first notes the reasons in
  each passage (hidden), then writes the answer. Answers now join 2 or 3 pages. The እንደራሴ reason
  appeared in 1 of 3 tries for the lead's exact question, although the passage is sent every time;
  it appears when the question says ካህን. flash-lite does not read every passage reliably.
- 8 questions were asked in the running app; all used the right page, and the one outside the books
  was declined.
- **Step 3: done, checked live.** For whole-part lists, each point carries its passage and the book's
  heading. The app looks the heading up in that passage or the one before or after it, and opens that
  page with the line highlighted. A point without a proven heading is marked, not hidden. The list is
  required (at least 3 points): whenever it could be empty, some requests got one sentence, and a
  single extra passage was enough to flip it. Required, 7 of 7 completed tries on 4 wordings gave
  12 points, 11 or 12 of them proven. Lists from books without «ክፍል»
  headings still show at most 3 overall sources.
- Steps 4 to 6: not started.

## Rules
- The Groq path and the evaluation baseline stay unchanged.
- At most one Gemini request per question. Never log question text or the key.
- Anything not checked live is marked "not checked live" here, and stays off `main`.

## To do on the PC
1. Pull the branch, run all tests, start the app.
2. Ask the confession question, «ለንስሐ አባት መናዘዝ ምን ይጠቅማል?», the ንስሐ list, ሜሮን, the second
   commandment, and one question the books cannot answer.
3. Leave about 25 seconds between list questions: each is about 65,000 tokens.
