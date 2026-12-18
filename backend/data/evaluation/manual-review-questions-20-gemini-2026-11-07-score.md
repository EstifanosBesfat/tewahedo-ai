# 20-question Gemini score after the complete-Amharic prompt

**Date:** 2026-11-07  
**Model:** `gemini-3.5-flash`  
**Corpus:** `10commandments`, `meron`, `halewotegziabher` parent chunks  
**Live answers:** [`manual-review-questions-20-gemini.json`](manual-review-questions-20-gemini.json)  
**Prior coverage run, kept:** [`manual-review-questions-20-gemini-2026-11-03.json`](manual-review-questions-20-gemini-2026-11-03.json)  
**10commandments-only baseline, kept:** [`manual-review-questions-20-gemini-2026-10-24.json`](manual-review-questions-20-gemini-2026-10-24.json)

Judged against expected answers in [`manual-review-questions-20.json`](manual-review-questions-20.json). An honest abstention is correct for out-of-scope questions and a product miss when the source book contains the answer. A full match states the claim the question asks from the right book. A secondary sentence can be missing when that decisive claim is present, which is how the 2026-11-03 score treated paraphrased-05.

This run used the prompt already in `backend/app/answers/groq.py`: complete Amharic, no inserted English, and the follow-on sentence when the passage states it. Parent collapse stayed at 5. The prompt still keeps 3 whole parents. Live search still drops a page whose text is only `www.ethiopianorthodox.org`.

## Totals

| Bucket | Count | IDs |
| --- | --- | --- |
| Full match | 14 | direct-03, 04, 05; paraphrased-03, 04, 05; logical-01, 02, 03, 04, 05; outside-01, 02, 03 |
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

Phase 3 expected 17–20/20. This run scores 14 correct of 18 judged. The two rate-limited rows abstained correctly on 2026-10-24, so they are not counted as misses here. The remaining product misses are the same three incomplete 10commandments answers and paraphrased-02. Coverage of meron and halewotegziabher still holds.

## Item notes

- **direct-01:** Still cites `10commandments:chunk-0022`. Now includes the source consequence that God does not acquit the person who uses the name in vain. Still drops «ይህ ሁለተኛው ትእዛዝ ደግሞ የሚያተኩረው በስመ እግዚአብሔር ላይ ነው».
- **direct-02:** Same answer as 2026-11-03. Cites `10commandments:chunk-0070` and stops at «አታመንዝር». The spouse definition and both covenant consequences are in that chunk.
- **direct-05:** Meaning «ዓለምን ፈጥሮ የሚገዛ» is present. The 2026-11-03 answer also said it is a የባሕርይ ስም. This run dropped that clause.
- **paraphrased-01:** Cites `10commandments:chunk-0016`. Covers forgetting love, obedience, and faith. Still drops the James sentence that the friend of the world has become an enemy of God.
- **paraphrased-02:** Abstains `missing_evidence`. A fresh search on this date put gold `10commandments:chunk-0076` at parent rank 7. The five-parent window was chunks 0056, 0057, 0092, 0082, and 0080. The prompt kept 0056, 0057, and 0092. Widening collapse from 5 to 7 would still leave rank 7 outside that top-3 prompt.
- **paraphrased-05:** Core match. Abraham’s «ሁሉን ቻይ ነኝ» is still not restated.
- **logical-03:** Still answers that leaving without communion is not the church’s law, and that the person should commune at once. The same-day «ምንም ሳይቀምሱ» clause from the 2026-11-03 answer is gone.
- **outside-03:** Correct abstention. The English word `passages` from 2026-11-03 is gone. No Latin script in this answer.
- **outside-04 / 05:** `rate_limit` after the free-tier retries. The 2026-10-24 baseline abstained both correctly. `answer_review_set.py` will keep the other 18 answers when these two are retried.

No scored answer inserted Latin script. logical-04 no longer needs an English-pronoun check; the answer is Amharic. The Filioque row was not re-measured.

## What this eval does not justify changing

1. **Parent width stays 5.** Rank 7 cannot enter a prompt that keeps the first 3 parents. Hybrid RRF stays out.
2. **No further prompt edit.** The complete-Amharic instruction removed the `passages` leak and added one real consequence on direct-01. It left direct-02 unchanged, left the James sentence out, and dropped clauses on direct-05 and logical-03. Another wording change would be unmeasured guesswork.
3. **URL-only page.** `halewotegziabher:chunk-0005` (`www.ethiopianorthodox.org`) is still stored in the processed units. Live search did not return it for paraphrased-02. The source PDF and the chunk files were not rewritten.

## Corpus still on disk

`backend/data/raw/` already contains real PDFs for the three indexed books: `10commandments.pdf`, `meron.pdf`, and `halewotegziabher.pdf`. Nothing new was ingested. The out-of-scope questions that these pamphlets do not answer are the number of mysteries, the length of ጾመ ነነዌ, the month of Timket, the meaning of Filioque, and the spices used to make meron.
