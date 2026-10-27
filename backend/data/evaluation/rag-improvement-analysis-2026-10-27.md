# Tewahedo RAG Pipeline Improvement Analysis
**Date:** 2026-10-27  
**Analyst:** AI Assessment  
**Status:** Recommendations Only — No Implementation

## Executive Summary

The current BGE-M3 dense retrieval pipeline achieves **perfect Recall@5 (100%)** on the 14-question official benchmark with 10commandments-only corpus. However, measured gaps exist:

1. **Corpus Coverage Gap:** 9/9 meron/halewotegziabher questions correctly abstained because only 15 of 197 indexed units (7.6%) come from those books
2. **Retrieval Ranking Gap:** 1 confirmed case where the correct parent ranked 9th at unit level, 7th at parent level, missing the 5-parent cutoff
3. **Generation Completeness Gap:** 3/6 answerable questions had incomplete answers despite citing the correct chunk
4. **Minor Language Leakage:** 2/20 questions inserted English fragments

**Key Finding:** The measured retrieval miss (paraphrased-02) would be **fixed by hybrid RRF** (rank 1 vs rank 7), but hybrid **regressed official metrics** (Recall@3 dropped from 100% to 85.7%). This is not a viable production change without re-tuning.

## 1. Current System State Verification

### 1.1 Vector Store Contents (Confirmed 2026-10-27)

```
Total vectors: 197
Document distribution:
  10commandments: 182 units (92.4%)
  halewotegziabher: 9 units (4.6%)
  meron: 6 units (3.0%)
Extraction methods:
  ocr: 196 units (99.5%)
  pymupdf: 1 unit (0.5%)
```

**Status:** Index contains all three books, but meron and halewotegziabher are severely underrepresented.

### 1.2 Answer Pipeline Confirmation

- **Corpus loading:** `answer_question.py` loads all three parent files correctly:
  - `10commandments.chunks.json`
  - `meron.chunks.json`
  - `halewotegziabher.chunks.json`
- **Retrieval:** BGE-M3 dense-only, top_k=20 units
- **Collapse:** Width=5, first-unique parent selection
- **Prompt selection:** `select_prompt_passages` keeps top 3 whole passages within 8000-token budget
- **Generation:** `gemini-3.5-flash`, temperature 0.5, Amharic system prompt

**Status:** Pipeline is correctly wired. No configuration bugs found.

### 1.3 Measured Performance (Gemini Run 2026-10-24)

**Out-of-scope abstentions:** 5/5 correct (set20-outside-01 through -05)

**Meron/halewotegziabher questions (missing from index):** 9/9 correctly abstained with `missing_evidence`
- direct-03, direct-04, direct-05
- paraphrased-03, paraphrased-04, paraphrased-05
- logical-03, logical-04, logical-05

**10commandments questions (6 answerable):**
- ✅ logical-01: Match, cited chunk-0032
- ✅ logical-02: Match, cited chunk-0076
- ⚠️ direct-01: Right chunk (chunk-0022), incomplete answer (dropped "this commandment is about God's name")
- ⚠️ direct-02: Right chunk (chunk-0070), incomplete answer (dropped spouse definition and covenant consequences)
- ⚠️ paraphrased-01: Right chunk (chunk-0016), incomplete answer (dropped James enemy sentence)
- ❌ paraphrased-02: Abstained `missing_evidence` when gold is chunk-0076

**Failure breakdown:**
- Not in vector store: 9 questions (all meron/halewotegziabher)
- Retrieved but outside prompt: 1 question (paraphrased-02, retrieval_failure)
- In prompt but incomplete: 3 questions (direct-01, direct-02, paraphrased-01, answer_generation)

## 2. Root Cause Analysis

### 2.1 Corpus Gap (9 misses)

**Evidence:**
- meron: 6 units vs. 182 for 10commandments
- halewotegziabher: 9 units vs. 182 for 10commandments
- Questions about meron baptism procedures, halewotegziabher theology → no searchable text

**Root cause:** Insufficient chunking/indexing of meron and halewotegziabher source PDFs.

**Impact:** 9/20 questions (45%) in the evaluation set abstain correctly but represent product gaps.

### 2.2 Retrieval Ranking Gap (1 confirmed miss)

**Case Study: set20-paraphrased-02**

**Question:** መስጠት የሚገባውን ሰው ሳይሰጥ ቢቀር፣ መጽሐፉ ይህን ከተደበቀ መውሰድ ጋር አንድ ዓይነት ብሎ ይቆጥረዋልን?  
("If you fail to give what should be given, does the book consider this the same as taking secretly?")

**Gold chunk:** `10commandments:chunk-0076` (Discusses that theft includes failing to tithe, not just secret taking)

**Dense retrieval results:**
- Unit rank: 9/20 (similarity 0.529)
- Parent rank after collapse: 7/5 → **excluded**
- Top 5 parents already filled by units 1–6: chunks 0056, 0057, 0092, 0082, 0080
- Final prompt: chunks 0056, 0057, 0092 (6347 tokens, nothing dropped for budget)

**Why it missed:**
- Dense query matched on giving/withholding words (መስጠት, ሳይሰጥ)
- Top-ranked pages discuss wages and general giving (chunks 0056, 0057, 0092)
- Gold chunk uses theft vocabulary (ሌብነት, ስርቆት, አሥራት) and ranked lower
- Semantic gap: paraphrased query vs. direct terminology

**Control case: set20-logical-02**
- Same gold chunk (0076)
- Query uses book's own phrase «ፈጽሞ አላየሁም»
- Unit rank 3, parent rank 3, **in prompt** → Gemini matched

**Diagnosis:** This is a **query-document vocabulary mismatch**, not a systemic retrieval failure. Dense embeddings did retrieve the chunk (rank 9/20), but collapse filled the 5-parent quota with higher-ranked alternatives.

### 2.3 Answer Generation Incompleteness (3 cases)

**Pattern:** Gemini cites the correct chunk but stops after the first sentence despite the full chunk being in the prompt.

**Examples:**

1. **direct-01** (chunk-0022):
   - Expected: Command text + "this commandment is about God's name"
   - Generated: Command text only
   - Missing: Second sentence that provides context

2. **direct-02** (chunk-0070):
   - Expected: «አታመንዝር» + spouse definition + consequences in both covenants
   - Generated: «አታመንዝር» only
   - Missing: Spouse definition and covenant consequences (all in same chunk)

3. **paraphrased-01** (chunk-0016):
   - Expected: Full explanation including James reference about worldly love vs. God's love
   - Generated: First part only
   - Missing: James "enemy of God" sentence

**Root cause:** System prompt says "Give a concise explanation matched to the question" and Gemini interprets this as answering minimally. The prompt does not instruct the model to use complete explanations when chunks contain supporting detail.

**Impact:** Not a retrieval problem. The evidence is present and cited, but the generation stops early.

### 2.4 Language Leakage (2 minor cases)

- **logical-04:** Inserted English "his" in Amharic answer
- **outside-04:** Inserted "(Filioque)" in Amharic answer

**Root cause:** Likely training data bleed from bilingual theological texts. Temperature 0.5 allows some variation.

**Impact:** Low severity. Does not block understanding.

## 3. Hybrid Retrieval Analysis

An offline RRF experiment was run on 2026-10-24 with the same 197-unit index.

**Hybrid RRF Protocol:**
- Dense: BGE-M3 cosine similarity
- Lexical: Lucene BM25 (k1=1.2, b=0.75), surface tokens, no stemmer
- Fusion: Reciprocal Rank Fusion, k=60 (not tuned)
- Parent collapse: Same width=5, first-unique

**Results on Official 14-Question Set:**

| Metric | Dense | Hybrid RRF | Change |
|--------|-------|------------|--------|
| Recall@3 | 14/14 (100%) | 12/14 (85.7%) | **-2 hits** |
| Recall@5 | 14/14 (100%) | 13/14 (92.9%) | -1 hit |
| Recall@10 | 14/14 (100%) | 14/14 (100%) | no change |

**Regressions:**
- `paraphrased-01`: Gold parent moved from rank 1 → 8 (out of top 3)
- `paraphrased-03`: Gold parent moved from rank 3 → 5 (out of top 3)

**Improvement on Traced Question (paraphrased-02):**
- Dense unit rank: 9 → Hybrid unit rank: **1**
- Dense parent rank: 7 → Hybrid parent rank: **1**
- In final prompt: no → **yes**

**Tradeoff:** Hybrid fixes paraphrased-02 but breaks two official questions that dense already solves.

**Conclusion:** Hybrid is not a viable production change with k=60. Would require:
1. Tuning k on the full question set
2. Potentially adding a BM25 Amharic analyzer with morphology
3. Accepting that lexical can hurt semantic similarity on paraphrased queries

## 4. Ranked Improvement Proposals

### Priority 1: Index Missing Books (HIGH IMPACT, LOW RISK)

**Target:** 9/9 meron/halewotegziabher abstentions

**Action:**
1. Verify that `backend/data/processed/meron.chunks.json` and `halewotegziabher.chunks.json` exist and contain prepared retrieval units
2. If missing, run the full preparation pipeline (chunking → retrieval unit splitting → embedding) on those PDFs
3. Re-index the prepared units into the BGE-M3 Chroma collection

**Expected improvement:**
- Would fix: 9 corpus-gap abstentions (if prepared units are high quality)
- Would not fix: paraphrased-02 (different book), generation incompleteness, language leakage

**Risk:** Low. These are new documents, not modifications to existing retrieval behavior.

**Estimated effort:** High if preparation is needed, low if units already exist and only indexing is required.

**Next step:** Check existence and quality of `backend/data/processed/meron.units.json` and `halewotegziabher.units.json`. If absent, investigate extraction and chunking logs.

---

### Priority 2: Increase Prompt Passage Limit (MEDIUM IMPACT, MEDIUM RISK)

**Target:** paraphrased-02 retrieval miss

**Current:** `PROMPT_PASSAGE_LIMIT = 3`  
**Proposed:** `PROMPT_PASSAGE_LIMIT = 5`

**Rationale:**
- paraphrased-02 gold parent ranked 7th, filled by units 1–6 into 5 parents
- Raising the limit from 3 → 5 keeps all collapsed parents
- Token budget: 8000 tokens, current usage 6347 for 3 passages → room for 2 more
- Hybrid would fix this specific case but breaks official questions

**Expected improvement:**
- Would fix: paraphrased-02 (parent rank 7 → still not in top 5, so this does NOT fix it)
- **Correction:** This does NOT fix paraphrased-02. The parent ranked 7th after collapse, but only 5 parents are kept. Raising the prompt limit to 5 only affects the final selection from those 5 parents.

**Revised proposal:** Increase **parent collapse width** from 5 → 7 or 10.

**New rationale:**
- paraphrased-02 gold parent ranked 7th after width=5 collapse
- Increasing width to 7 or 10 would include it in the parent pool
- Then `select_prompt_passages` can pick the top 3 (or 5) from a larger set

**Expected improvement:**
- Would fix: paraphrased-02 (parent rank 7 → included in pool)
- Would not fix: meron/halewotegziabher corpus gap, generation incompleteness

**Risk:** Medium. More passages in the prompt may dilute focus or introduce noise. May hit token budget limits on longer chunks.

**Tradeoff:** This increases retrieval recall at the cost of potentially adding less relevant passages to the context.

**Recommendation:** Test with width=7 first. Measure impact on official 14-question set and on token usage.

---

### Priority 3: Refine Generation Prompt for Completeness (LOW IMPACT, LOW RISK)

**Target:** 3 incomplete answers (direct-01, direct-02, paraphrased-01)

**Current prompt instruction:**
> "Give a concise explanation matched to the question, without generic filler, unnecessary repetition, or a lengthy introduction."

**Problem:** "Concise" is interpreted as minimal. The model stops after answering the literal question, even when the cited chunk contains directly supporting elaboration.

**Proposed addition:**
> "When a cited passage contains additional relevant context or explanation that directly supports the answer, include it. Do not truncate supporting detail that appears in the same passage."

**Expected improvement:**
- Would fix: direct-01, direct-02, paraphrased-01 (encourages fuller use of cited chunks)
- Would not fix: corpus gap, paraphrased-02 retrieval miss

**Risk:** Low. May slightly increase answer length, but should not introduce unsupported claims since it still constrains to cited passages.

**Testing:** Rerun the 6 answerable 10commandments questions and compare completeness.

---

### Priority 4: Query Expansion or Reformulation (EXPERIMENTAL, HIGH RISK)

**Target:** Vocabulary mismatch cases like paraphrased-02

**Approaches:**

**Option A: Multi-query retrieval**
- Generate 2–3 paraphrases of the user question using an LLM
- Search with each variant
- Merge results (RRF or score-based fusion)

**Example:**
- Original: "If you fail to give what should be given, does the book consider this the same as taking secretly?"
- Expansion 1: "Is failing to tithe considered theft?"
- Expansion 2: "What does the book say about not giving what you owe?"

**Option B: Add synonyms/morphological variants to query**
- Expand Amharic query with common synonyms (መስጠት → ማዋጣት, መውሰድ → ሌብነት/ስርቆት)
- Requires Amharic linguistic resources

**Expected improvement:**
- Would fix: paraphrased-02 and similar vocabulary-mismatch cases
- Would not fix: corpus gap, generation incompleteness

**Risk:** High. May introduce noise, degrade precision, require significant testing.

**Tradeoff:** Precision vs. recall. More queries increase chances of finding relevant chunks but also increase false positives.

**Recommendation:** Low priority. Only pursue if retrieval gaps persist after corpus indexing and width adjustments.

---

### Priority 5: Hybrid Retrieval with Tuned RRF (EXPERIMENTAL, HIGH RISK)

**Target:** paraphrased-02 (and potentially other paraphrased queries)

**Current status:** Hybrid with k=60 breaks official metrics (Recall@3: 100% → 85.7%)

**Required work:**
1. Tune k on the 14-question official set + traced questions (grid search or cross-validation)
2. Consider separate BM25 for Amharic (e.g., custom analyzer with morphology-aware tokenization)
3. Measure precision/recall tradeoffs at each cutoff

**Expected improvement:**
- Would fix: paraphrased-02 (currently rank 1 with k=60)
- Risk: May still regress other questions if tuning overfits

**Tradeoff:** Dense-only is already at 100% Recall@5 on official questions. Hybrid must match or exceed that baseline without regressions.

**Recommendation:** Low priority. Only pursue if simpler approaches (corpus indexing, width increase) fail to close the gap.

---

### Priority 6: OCR Quality Improvements (MAINTENANCE, MEDIUM EFFORT)

**Current:** 196/197 units are OCR-extracted, some with noise (ቀሳል for ቀላል, damaged citations)

**Impact:** OCR noise exists but is not the primary cause of measured misses. logical-01 still matched despite OCR errors.

**Recommendation:** Monitor, but do not prioritize over corpus gaps and retrieval ranking fixes.

**Possible actions:**
- Fine-tune Tesseract Amharic model on religious texts
- Add post-OCR correction rules for common errors
- Re-extract high-value pages with manual cleanup

---

## 5. Proposed Action Plan

**Phase 1: Index Missing Books (Weeks 1–2)**
1. Confirm existence of prepared retrieval units for meron and halewotegziabher
2. If missing, run chunking and retrieval-unit preparation
3. Embed and index units into the live BGE-M3 collection
4. Rerun the 20-question evaluation set
5. **Expected outcome:** 9 corpus-gap abstentions should now succeed (if source quality is high)

**Phase 2: Increase Parent Collapse Width (Week 3)**
1. Change collapse width from 5 → 7 in `answer_question.py` and `answer_review_set.py`
2. Rerun paraphrased-02 diagnostic to confirm chunk-0076 enters the prompt
3. Run full 20-question set to measure impact on other questions
4. **Expected outcome:** paraphrased-02 should succeed; measure any regressions

**Phase 3: Refine Generation Prompt (Week 3)**
1. Update `SYSTEM_PROMPT` in `groq.py` and `gemini.py` to encourage fuller use of cited passages
2. Rerun direct-01, direct-02, paraphrased-01
3. **Expected outcome:** Answers include complete chunk content, not just first sentence

**Phase 4: Evaluate and Iterate (Week 4)**
1. Measure final metrics on the 20-question set
2. Compare against baseline (2026-10-24 Gemini run)
3. If significant gaps remain, consider experimental approaches (query expansion, hybrid tuning)

---

## 6. Summary Table: What Fixes What

| Improvement | Corpus Gap (9) | Retrieval Miss (1) | Generation Incompleteness (3) | Language Leakage (2) |
|-------------|----------------|-------------------|-------------------------------|---------------------|
| **Index missing books** | ✅ Yes | ❌ No | ❌ No | ❌ No |
| **Increase collapse width (5→7)** | ❌ No | ✅ Yes | ❌ No | ❌ No |
| **Increase prompt limit (3→5)** | ❌ No | ❌ No* | ⚠️ Maybe | ❌ No |
| **Refine generation prompt** | ❌ No | ❌ No | ✅ Yes | ⚠️ Maybe |
| **Query expansion** | ❌ No | ⚠️ Maybe | ❌ No | ❌ No |
| **Hybrid RRF (tuned)** | ❌ No | ⚠️ Maybe** | ❌ No | ❌ No |

\* Prompt limit increase does not fix retrieval miss because the parent was outside the 5-parent collapse pool  
\** Hybrid fixes paraphrased-02 but regressed official questions with k=60; requires tuning

---

## 7. Open Questions

1. **Do prepared retrieval units exist for meron and halewotegziabher?**  
   Check: `backend/data/processed/meron.units.json`, `halewotegziabher.units.json`

2. **What is the quality of existing meron/halewotegziabher extracted text?**  
   Check: `backend/data/extracted/meron.json`, `halewotegziabher.json`  
   If OCR quality is low, may need manual correction before chunking/indexing.

3. **What is the average token length of parent chunks?**  
   If most chunks are <2000 tokens, increasing from 3 → 5 passages may still fit the 8000-token budget.  
   If chunks are long (>2500 tokens), may hit budget limits.

4. **Are there other paraphrased queries in the official 14-question set that are at risk with width=5?**  
   Check parent ranks for all official questions to identify near-misses (ranks 6–10).

5. **What is the actual Amharic morphology in the corpus?**  
   BM25 with surface-form tokens may miss morphological variants. A stemmer or morphological analyzer could improve lexical recall, but requires Amharic NLP resources.

---

## 8. Conclusion

The current system is **not broken** for the 10commandments corpus (100% Recall@5 on official questions). The measured gaps are:

1. **Predictable corpus gaps** (meron/halewotegziabher underindexed) → Fix by indexing
2. **Single confirmed retrieval miss** (paraphrased-02, rank 7) → Fix by increasing collapse width
3. **Generation incompleteness** (3 cases, correct chunk cited) → Fix by prompt refinement
4. **Minor language leakage** (2 cases) → Low priority

**Recommended first steps:**
1. Index missing books (high impact, low risk)
2. Test collapse width=7 (targets the measured miss without risking official questions)
3. Refine generation prompt (improves answer quality without changing retrieval)

**Do not deploy hybrid RRF** without re-tuning and regression testing. The k=60 experiment broke working queries.

**Do not pursue query expansion or advanced techniques** until simpler fixes are exhausted. The baseline is strong; surgical fixes are sufficient.
