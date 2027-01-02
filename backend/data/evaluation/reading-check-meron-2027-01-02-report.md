# A better reading of ምስጢረ ሜሮን, 2 January 2027

**Tested, and taken out again. The app uses the old text.** The lead approved putting it in, with one rule: undo it if answers get worse. The new text
repaired what it should, but one question that has nothing to do with this book got worse, and the test could not be finished today.
**Judged by Claude alone.**

## The new text

It comes from the typed letters in the PDF, in the same way as ህላዌ እግዚአብሔር. All 75 printed lines with Amharic text were compared by eye with the new text. No
difference was found.

- The old text has a mistake in 56 of 688 words. One changes a teaching: page 1 says that the baptised person is **born** of the Holy Spirit
  («መወለዱ»), and the old text says **taken** («መወስዱ»).
- **The app never had three printed lines** (page 2, top: the temple vessels were anointed too). The cleaning step took them for a page heading.
- **The same step dropped the first line of text on five pages of አሠርቱ ትእዛዛት:** pages 25, 38, 44, 46 and 47. This was checked on the page pictures. On page
  46 the lost line holds the start of "obedience is better than sacrifice". Nothing was changed there yet.

## Before and after

| | Old text | New text |
|---|---|---|
| Four questions about the wrong or missing lines, chosen for that reason | 0 of 12 answers right | 12 of 12 right |
| Two other questions about this book | 6 of 6 right | 6 of 6 right |
| Older question "what does the oil confirm?" | 3 of 3 say "taken" | 2 of 2 say "born" |
| Main test, the 7 questions that get a passage of this book | 57 of 60 points | 64 of 77 points |
| - of these, question 18 | 10 of 12, never refused | 7 of 15, **refused in 2 of 5 tries** |
| - of these, question 11 | 9 of 9 | 12 of 15 |
| Outside questions declined | 18 of 18 | 12 of 12 |
| Search: everything needed is sent | 62 of 62 questions | 62 of 62 questions |

## Why it was taken out

Question 18 asks about a Christian's true riches, and its answer is in another book. With the new text the five best passages and all nearby passages are
the same as before; one unrelated passage further down was swapped for another. So the new text did not mislead the answer. But
the refusal came twice in five tries, and in none of the earlier kept results, so it cannot be called luck.

**What is known:** the app refuses a whole answer when Gemini names a passage that was not sent, or when none of its quotes is found in the book. That
rule is right for wrong quotes. It may be too strict when only one of several sources has a wrong name.
**What is not known:** which of the two happened. The test did not save it. Now it does (`refused` in the results).

## The one word, later the same day

The lead approved the waiting correction «መወስዱ» → «መወለዱ» for the old text. It changes one word in one passage, and the search finds the same passages.
**The answers are not tested yet.** The saved requests are in `backend/data/exports/meron-word-test/`.

- Ask first: `meron-wrong-01`, `set20-paraphrased-03` and `set20-direct-03`. Their answers said "taken" before.
- Then the other questions that receive this passage: 4, 29, 35 and 40 of the main test.
- Ask question 18 with it. Its passages do not hold this word, so nothing should change there.

From now on, the "old text" in the steps below means the text with this word corrected.

## To finish it

Google's 500 free requests for the day were used up. Still missing: 14 older answers and 11 extra tries with the new text, and 18 with the old.

1. Ask question 18 more often with both texts, and read `refused`.
2. If the cause is in the app's rule, repair that first, with its own test, and measure again.
3. Ask the missing tries. Then put the new text in if nothing important is worse.

Everything is ready in `backend/data/exports/meron-new-reading/` (on the laptop only): the new files, the new search index, and the saved searches
for both texts. The 27 words that are joined over a line end are in `backend/data/layouts/meron.json`; a person has not checked them.

Results: `answer-test-results-2027-01-02-meron-reading.json`.
