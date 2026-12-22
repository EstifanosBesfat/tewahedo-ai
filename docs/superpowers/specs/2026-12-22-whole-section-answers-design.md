# Whole-section answers for list questions (design)

Approved by the project lead on 2026-12-22.

**Why:** «ንስሐ ለመግባት የሚያስፈልጉ ቅድመ ዝግጅቶች ምን ምን ናቸው?» got one point. The book lists about 12,
over 34 pages, and the model sees only 3 passages.

**Behavior:** when a question asks for a list or "how to", and a top-5 passage lies in a book
part (ክፍል) whose title is close to the question, Gemini gets that whole part before the usual
3 passages. All other questions are unchanged. At most 3 sources are still shown.

**Choosing the part** (measured on 18 questions I wrote, BGE-M3 similarity to the part title):
- Votes from search hits pick the wrong part, because the introduction repeats every topic.
- Title similarity of at least 0.70 among parts that hold a top-5 passage: 9 of 11 list
  questions right, 1 not expanded, 1 wrong part. No unwanted expansion in 7 others.
- The threshold was set on these same questions, so expect somewhat worse on new ones.

**Reliability:** at temperature 0.5 the same request listed 12 points twice and only 2 once.
At 0 it listed all 12 in each of the 2 completed tries, so whole-section requests use 0. Repeating
the question after the passages made it worse (2 points, twice). A request is about 65,000 tokens;
several within a minute hit the free per-minute limit.

**Update, same day:** with the usual passages first, a live question still got 2 of 12 points at
temperature 0. The part now goes first, and the points come back in their own field, listed first
in the schema (last in the schema gave 1 point). All 4 completed tries then listed all 12.

**Limits:** only parts headed by a line «ክፍል <number>» are known, today only in የንስሐ ሕይወት.
A part over 120,000 characters is not sent. The Groq path is unchanged.

**Rejected:** more passages for every question (did not fix it, and costs quota); asking Gemini
to choose from a table of contents (a second request against a small daily quota).
