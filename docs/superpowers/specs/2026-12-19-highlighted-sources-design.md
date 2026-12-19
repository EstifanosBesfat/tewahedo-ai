# Highlighted, ranked sources (design)

Approved by the project lead on 2026-12-19 (option B).

**Why:** a citation shows a whole 1,200-character block. The reader should see the exact
sentences the answer rests on, and the best sources first, so they can check it themselves.

**Goals**
- Up to 3 sources, ordered by Gemini, labeled ከፍተኛ (high) or መካከለኛ (medium). No percentages.
- A source appears only if it directly helps answer the question (project lead's rule).
  Gemini may mark one "low"; low sources are never shown. The list is never padded.
- Each source marks the exact quoted sentences in its text, and on a picture of the scanned page.
- Displayed quotes are always the stored book text, never Gemini's copy of it.
- If a quote is not in the book, that source is dropped. If none is left, the answer abstains.
- If the lines cannot be located on the page, show the page with a note, not a guess.

**Non-goals:** a full PDF viewer, changing the stored text or index, highlighting
ሃይማኖተ አበው (not live), translating the whole page into Amharic.

**Approaches:** A, excerpt only (cheap, nothing marked on the page). **B, excerpt plus page
picture (chosen).** C, PDF.js viewer (most work; can reuse B's positions later).

**Policy change:** roadmap decision "ranked by a reranker" becomes "ranked by Gemini for now,
shown as levels". The reranker (M7) can replace it.

**Builder's calls:** quotes match ignoring spaces and punctuation, with up to 15% differing
letters, because Gemini tends to silently fix OCR spelling. The Groq path is unchanged.
A "missing evidence" abstention shows no sources; a "contradictory evidence" one still does.
