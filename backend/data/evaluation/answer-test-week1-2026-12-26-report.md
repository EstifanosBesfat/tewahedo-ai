# Week 1 measurements, 26 December 2026

Model: gemini-3.5-flash-lite, the same passages for every comparison.
**All points and errors were judged by Claude alone.** No other person has checked them.
This is not the unseen test. That test waits for the lead's real questions.

## What changed in the app

Before an explained answer is shown, Gemini now reads it a second time next to the book passages.
A claim that the passages do not support is put right or taken out. The other sentences stay as they were.
If nothing is supported, or if the check itself fails, the reader does not get the answer.

## The second check

| | Careful check (kept) | Quick check (not kept) |
|---|---|---|
| Errors I planted in good answers | 11 of 12 caught | 10 of 12 caught |
| Errors Gemini really made | 3 of 3 caught | 1 of 3 caught |
| Good answers changed without need | 1 of 47 | not measured |
| Extra time, middle value | 13 seconds | 6 seconds |
| Extra cost, paid price | 1.1 US cents | 0.5 US cents |

The three real errors are answer 8 below, the wrong word in the first version of answer 26, and a reversed meaning in
question 15 from a trial wording. Only answer 8 came from the version of the app that was in use.
The one needless change took a linking sentence out of answer 10 ("this shows how sin grows step by step").
The corrections were read one by one. They change only the wrong claim, but once the check took a wrong claim out
instead of putting it right.

Three faults of the check itself were found and fixed on the way:
- It wanted to remove "the sources do not say which spices" from answer 35. Such honest sentences now stay.
- It once copied the reader's question into the answer.
- It was cut off on long answers, so answer 8 would have ended in an error message.

**The real error.** Answer 8 of 24 December called Joshua «እግዚአብሔር ኢያሱ» (God Joshua). The printed page says
«ነቢየ እግዚአብሔር ኢያሱ» (Joshua, the prophet of God). The answer also used the story of Achan for confession to God,
while the book uses it for confession to a priest (የንስሐ ሕይወት, PDF page 74). The answer had been scored as complete,
because the score counts missing points and not wrong claims. The check corrected both faults in that answer.

**The same error came back, and the check missed it.** When the finished app was asked again, answer 8 put Achan in the right
place but still wrote «እግዚአብሔር ኢያሱ», and the check let it pass. The cause is in the scanned text: a stray mark splits the
title, «ነቢየ ፪፤ እግዚአብሔር ኢያሱ». The printed page has no such mark. With the mark taken out, 3 of 3 new answers were free of the
error. Of the places searched, no other holy name or title in the six live books is broken in a way that changes who is meant.
So the check is a safety net and not a guarantee. **This correction is the most urgent one to approve.**

**What it cannot do**
- It missed one planted error: "vainglory stops after death" instead of "goes on after death".
- It compares with the stored text, so it often cannot see a word that the scan itself got wrong.
- It does not look at list answers made from a whole book part. Each of their points has its own quote.
- Every checked question needs two requests. The free tier allows 500 requests a day and about 15 a minute, so all readers
  together could ask only about 250 questions a day and 7 a minute.

## Steadiness

The nine questions that were incomplete on 24 December, three tries each, before the check was added: **53 of 78 points**.

| Question | 14 | 15 | 16 | 18 | 19 | 6 | 9 | 21 | 28 |
|---|---|---|---|---|---|---|---|---|---|
| Points in three tries | 3 of 6 | 3 of 6 | 5 of 9 | 8 of 9 | 3 of 6 | 6 of 9 | 11 of 12 | 8 of 12 | 6 of 9 |

14, 15 and 19 miss the same point every time. The others change from try to try.

## The steady misses: cause found, not fixed

The right passage reaches Gemini, and the right page is cited. The point is already missing from the notes Gemini makes
before it writes. The missing points are what the passage rules out, leads to, warns about, or shows in practice.

Two general wordings were tried. Neither uses words from these questions.

| | Today's wording | Wider wording | Limited wording |
|---|---|---|---|
| The 9 questions, three tries | 53 of 78 | 70 of 78 | about 64 of 78 |
| 15 older questions not used for tuning, one try | 34 of 44 | 37 of 44 | 38 of 44 |

**Neither was kept.** The wider wording made answers about 25 to 75% longer, with sentences that did not help. In a comparison
where Claude did not know which answer was which, today's wording was preferred 7 times, the wider one 5 times, and 3 were equal.
The limited wording once reversed the meaning in question 15, and it made one answer too short.
Both sometimes repeated a wrong word from the scan. They can be tried again now that the second check exists.

## Words the scan got wrong

Each was compared with the picture of the printed page. They are listed in `data/sources/corrections.json` as proposed.
Nothing changes in the app until a person approves them, and the stored book text is never edited.

| Book, PDF page | The scan has | The page prints | Why it matters |
|---|---|---|---|
| የንስሐ ሕይወት, 74 | ነቢየ ፪፤ እግዚአብሔር ኢያሱ | **ነቢየ እግዚአብሔር** ኢያሱ | answers call Joshua God |
| ሜሮን, 1 | ከመንፈስ ቅዱስ መወስዱ | ከመንፈስ ቅዱስ **መወለዱ** | "taken from" instead of "born of" the Holy Spirit |
| ሰማዕትነት አያምልጣችሁ, 39 | ከአብ እንደ ተወሰደ | ከአብ እንደ **ተወለደ** | "taken from" instead of "born of" the Father |
| ሰማዕትነት አያምልጣችሁ, 34 | ዩንግል | **ድንግል** | "virgin" became a word with no meaning |
| ሰማዕትነት አያምልጣችሁ, 22 | ንስሐ ቅርብ ነው | ንስሐ **ለመግባት** ቅርብ ነው | a lost word |
| ሰማዕትነት አያምልጣችሁ, 82 | ተዋሕሶ | **ተዋሕዶ** | a word with no meaning |

This was a search for a few important words, not a full reading of the books. More errors are likely.

## Cost and speed for one normal question

| | Words sent and written (tokens) | Paid price | Time, middle value |
|---|---|---|---|
| Answer | 12,800 in, 3,300 out | 1.2 US cents | 11 seconds |
| Second check | 11,800 in, 3,200 out | 1.1 US cents | 13 seconds |
| **Together** | | **about 2.4 US cents** | **about 24 seconds** |

Questions that need a whole book part cost more and were not measured.
Prices: https://ai.google.dev/gemini-api/docs/pricing

## The whole test with the finished app

**Not finished: 24 of 37 questions.** Gemini's free limit of 500 requests a day was used up by today's measurements.
Questions 25 to 40, with all 5 outside questions, are still to be asked. The same command continues where it stopped:

    python -m scripts.run_answer_test --prepared data/exports/answer-test-2026-12-24.requests.json --workers 3 --out data/evaluation/answer-test-results-2026-12-26-checked.json

| The same 24 questions, one try each | 24 December | With the check |
|---|---|---|
| Expected points included | 72 of 81 | 72 of 81 |
| Complete answers | 16 of 24 | 15 of 24 |
| Answers with a wrong claim that was found | 1 (answer 8) | 1 (answer 8 still calls Joshua God) |

- Question 2 lost a point ("ንጽሕና") and question 16 gained one. The check does not look at list answers such as
  question 2, so this is the usual change from try to try.
- The check corrected nothing in these 24 answers.
- Today's answers were read against the expected points. Only answer 8 was compared with the printed page,
  so other wrong claims may have been missed.
- The last full score is still the one of 24 December: 28 of 37 complete and 90 of 101 points. All 30 explained answers of that run
  were also given to the check: 28 stayed the same, answer 8 was corrected, and answer 10 lost one linking sentence.
- The outside questions were declined 30 of 30 times today, but with the wider trial wording, which is not in the app.
  With today's wording they were declined 5 of 5 times on 24 December. The check does not touch refusals.
