# A free search for the app on the internet, 27 December 2026

**Why.** The lead has no money for a server. Free hosts give 512 MB of memory, and the search model on the laptop (BGE-M3)
needs over 2 GB. So the search online has to be done by a free service. Three were compared.

**Not finished:** Google allows 1,000 texts a day. 61 of the 978 texts, all from ሰማዕትነት አያምልጣችሁ, were not ready.
Questions that need one of those passages were left out of the first table. No question of the second table needs one,
but the new search also had slightly fewer wrong passages to choose from. All of this is repeated when the index is complete.

## The search alone

How often the right passage was among the best results, and how much of the needed evidence was in the best five.
The two Google models searched the 817 passages that both had. BGE-M3's saved results come from all passages, which is
slightly harder.

| | Right passage first | In the best 3 | In the best 5 | Evidence in the best 5 |
|---|---|---|---|---|
| **Answer test, 30 questions** | | | | |
| `gemini-embedding-001` (chosen) | 22 | 28 | 30 | 0.94 |
| `gemini-embedding-2` | 17 | 26 | 27 | 0.86 |
| BGE-M3 (laptop) | 17 | 23 | 25 | 0.74 |
| **Older questions (gold v4), 37 questions** | | | | |
| `gemini-embedding-001` (chosen) | 26 | 29 | 29 | 0.75 |
| `gemini-embedding-2` | 22 | 27 | 28 | 0.75 |

The newer Google model was worse for these Amharic books, so the older one was chosen. Google says it will not end before
14 May 2028.

## Everything that Gemini reads

The app also sends passages that share words with the question, their neighbours, and sometimes a whole book part.
This table counts all of it (`scripts/compare_prepared.py`).

| | Right passage first | In the best 5 | Everything needed is sent | Average share sent |
|---|---|---|---|---|
| **Answer test, 32 questions** | | | | |
| Laptop search | 18 | 27 | 30 | 0.97 |
| New search | 24 | 32 | 32 | 1.00 |
| **Older questions, 30 questions** | | | | |
| Laptop search | 21 | 28 | 29 | 0.99 |
| New search | 26 | 29 | 30 | 1.00 |

No question got less evidence than before. The amount of text sent is about the same (3% less).

## The answers

All 37 questions were asked once with the new search. Results: `answer-test-results-2026-12-27-gemini-search.json`.
**Judged by Claude alone,** by the same rule as before: a point counts when its main part is in the answer.

| 37 questions | Laptop search, 26 December | New search |
|---|---|---|
| Expected points included | 91 of 101 | 90 of 101 |
| Complete answers | 27 of 37 | 28 of 37 |
| Outside questions declined | 5 of 5 | 5 of 5 |
| Answers with a wrong claim that was found | 1 (answer 8) | **2 (answers 3 and 13)** |

**The answers are about as good as before, not better.** The new search finds more, but most missing points were already lost
after the search, when Gemini makes its notes.

- Better: 2 (one point), 9 (one point), 18 (one point). Worse: 3, 12, 16 and 28 (one point each).
- Incomplete now: 3, 6, 12, 14, 15, 16, 19, 21 and 28.
- Answers 26 and 35 leave out a small part of a point. Counted strictly, 26 would lose it: 89 points and 27 complete.
  35 left out the same part before.

**Answer 3 calls Joshua God** («እግዚአብሔር ኢያሱ»). It is the known scanning error on PDF page 74 of የንስሐ ሕይወት, which was in
answer 8 before. This time answer 8 did not use the example. The new search sends that passage for 5 test questions, the old one
for 3, so the error can appear more often. The first word correction removes it, and it waits for approval.

**Answer 13 says something the book does not say about Jacob.** The printed page (PDF page 64) says that Jacob would not repent
*if he thought* (ካሰበ) he was wise to take the birthright. The answer says that he did think so and does not repent. The scan is right
here, so this is Gemini's mistake, and the second check let it pass. The laptop search never sent this passage for question 13.

Only the examples in answers 3, 13 and 30 were compared with the book text. Other wrong claims may have been missed.

**Decision.** The free host has no other choice than the new search. On the laptop the old search stays for now, because the test did
not get better. When the index is complete: repeat the comparison, and ask questions 3 and 13 three times each.

## When a whole book part is sent

A list question ("which are the...") can get a whole part of a book when the question is close enough to the part's title.
The two models measure closeness differently, so the limit had to be set again. In the 17 list questions of both tests, the two
that need a whole part scored 0.85 and 0.98, and the closest wrong part scored 0.80. The limit is 0.825, which gives
the same choices as on the laptop. **It rests on only two right examples,** so check it again when books are added.

## The packed app

Started on the laptop with only the packages that the free host gets, and a real Postgres database.

| | |
|---|---|
| Ready to answer after | about 2 seconds |
| Memory in use | 70 MB at the start, about 125 MB after answers (the host allows 512 MB) |
| Processor time for one question | 0.1 to 1.1 seconds |
| Time for one answer | 7 to 27 seconds, nearly all of it waiting for Gemini |
| After a restart with an empty disk | testers are still signed in, and the counts are kept |

The free host has a tenth of a processor, so starting takes longer there. That was not measured.
