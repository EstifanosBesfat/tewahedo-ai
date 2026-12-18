# 20-question Gemini score after meron/halewotegziabher coverage

**Date:** 2026-11-03  
**Model:** `gemini-3.5-flash`  
**Corpus:** `10commandments`, `meron`, `halewotegziabher` parent chunks  
**Answers for this score:** [`manual-review-questions-20-gemini-2026-11-03.json`](manual-review-questions-20-gemini-2026-11-03.json)  
**Baseline kept:** [`manual-review-questions-20-gemini-2026-10-24.json`](manual-review-questions-20-gemini-2026-10-24.json) (10commandments-only)

Judged against expected answers in [`manual-review-questions-20.json`](manual-review-questions-20.json). An honest abstention is correct for out-of-scope questions and a product miss when the source book contains the answer.

## Totals

| Bucket | Count | IDs |
| --- | --- | --- |
| Full match | 13 | direct-03, 04, 05; paraphrased-03, 04, 05; logical-01, 02, 03, 04, 05; outside-01, 02, 03 |
| Incomplete (right chunk, dropped follow-on) | 3 | direct-01, direct-02, paraphrased-01 |
| Retrieval miss | 1 | paraphrased-02 |
| API rate limit | 2 | outside-04, outside-05 |
| **Scored** | **18 / 20** | two out-of-scope items not judged this run |

By source book (answerable questions only):

| Source | Result |
| --- | --- |
| meron | 5 / 5 full match (direct-03, 04; paraphrased-03; logical-03, 04) |
| halewotegziabher | 4 / 4 full match (direct-05; paraphrased-04, 05; logical-05) |
| 10commandments | 2 full, 3 incomplete, 1 retrieval miss |
| Out of scope | 3 / 3 scored items abstained `missing_evidence` |

Phase 3 expected 17–20/20 after coverage restore, with meron ≥2/3 and halewotegziabher ≥4/6. Coverage restore worked: meron and halewotegziabher no longer abstain `missing_evidence`. The remaining misses are generation completeness, one ranking hole, and two free-tier rate limits.

## Item notes

- **direct-01:** Cites `10commandments:chunk-0022`. States the commandment and drops “this commandment is about God's name.”
- **direct-02:** Cites `10commandments:chunk-0070`. States «አታመንዝር» and drops the spouse definition and covenant consequences.
- **paraphrased-01:** Cites `10commandments:chunk-0016` (gold file lists chunk-0015). Covers forgetting love/obedience/faith; drops the James “enemy of God” sentence.
- **paraphrased-02:** Abstains `missing_evidence`. Cites chunks 0056 and 0057, not gold `10commandments:chunk-0076`. Same ranking hole as 2026-10-24.
- **paraphrased-05:** Core match (“nothing is impossible”). Abraham’s «ሁሉን ቻይ ነኝ» is not restated.
- **outside-03:** Correct abstention, but inserts the English word `passages`.
- **outside-04 / 05:** `rate_limit` after two retries. The 2026-10-24 baseline abstained both correctly. Re-run those two rows when the free tier resets; `answer_review_set.py` will keep the other 18 answers.

## What this eval still justifies

1. **Completeness prompt:** Gemini still stops after the first sentence on direct-01, direct-02, and paraphrased-01.
2. **Amharic-only:** outside-03 leaked English `passages`. Filioque (outside-04) was not re-measured because of the rate limit.
3. **URL-only page:** `halewotegziabher:chunk-0005:unit-01` (`www.ethiopianorthodox.org`) is still in the BGE-M3 index. Live search should drop it.
4. **Parent width 5 → 7: do not change.** Gold parent for paraphrased-02 was rank 7, but `select_prompt_passages` still keeps only the top 3 whole parents. Widening collapse cannot put rank 7 into that prompt. Hybrid RRF remains out because it dropped official Recall@3.

## Next corpus gaps these questions already name

Out-of-scope items that abstained correctly and that a larger catechism should cover: number of mysteries, length of ጾመ ነነዌ, month of Timket, meaning of Filioque, spices used to make meron.
