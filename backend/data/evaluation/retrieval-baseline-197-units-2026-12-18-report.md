# Retrieval baseline on the 197-unit index (2026-12-18)

Read-only run of the production search path on `ground-truth-v3` (14 eligible questions; excluded: direct-01). Only the questions were embedded. The index, units, and earlier results were not modified.

| Metric | 182 units (frozen) | 197 units (this run) |
| --- | --- | --- |
| Recall@1 | 12/14 | 12/14 |
| Recall@3 | 14/14 | 14/14 |
| Recall@5 | 14/14 | 14/14 |
| MRR@5 | 0.917 (recomputed 2026-12-17) | 0.917 |
| nDCG@5 | not recorded | 0.817 |

## By question type

| Type | Questions | Rank-1 hits | MRR@5 | nDCG@5 |
| --- | --- | --- | --- | --- |
| conceptual | 5 | 5 | 1.0 | 0.8766 |
| direct | 4 | 3 | 0.875 | 0.8467 |
| paraphrased | 5 | 4 | 0.8667 | 0.7348 |

## Rank changes against the 182-unit baseline

None. Every eligible question keeps its first relevant parent rank.

## Units from meron or halewotegziabher in the eligible top 20

- `halewotegziabher:chunk-0003:unit-01`
- `halewotegziabher:chunk-0003:unit-02`
- `meron:chunk-0003:unit-02`
- `meron:chunk-0004:unit-01`

## Limits

- 14 questions from one book. This baseline cannot show quality on meron, halewotegziabher, or new books.
- Several questions and the OCR text share OCR spellings (for example «አግዚአብሔር»).
