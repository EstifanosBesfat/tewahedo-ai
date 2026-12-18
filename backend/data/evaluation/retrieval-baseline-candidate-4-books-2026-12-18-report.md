# Retrieval baseline: candidate-4-books (2026-12-18)

Read-only run of the production search path on `ground-truth-v3` (14 eligible questions; excluded: direct-01). Only the questions were embedded. The index, units, and earlier results were not modified.

Index: `data\vectorstore\bge-m3-candidate`, 2545 units, books: 10commandments, meron, halewotegziabher, haymanote-abew.

| Metric | 182 units (frozen) | candidate-4-books (this run) |
| --- | --- | --- |
| Recall@1 | 12/14 | 12/14 |
| Recall@3 | 14/14 | 14/14 |
| Recall@5 | 14/14 | 14/14 |
| MRR@5 | 0.917 (recomputed 2026-12-17) | 0.917 |
| nDCG@5 | not recorded | 0.801 |

## By question type

| Type | Questions | Rank-1 hits | MRR@5 | nDCG@5 |
| --- | --- | --- | --- | --- |
| conceptual | 5 | 5 | 1.0 | 0.8292 |
| direct | 4 | 3 | 0.875 | 0.8467 |
| paraphrased | 5 | 4 | 0.8667 | 0.7348 |

## Rank changes against the 182-unit baseline

None. Every eligible question keeps its first relevant parent rank.

## Units from other books in the eligible top 20

- `halewotegziabher:chunk-0003:unit-01`
- `haymanote-abew:p0018-08:unit-01`
- `haymanote-abew:p0038-04:unit-01`
- `haymanote-abew:p0049-01:unit-01`
- `haymanote-abew:p0049-01:unit-02`
- `haymanote-abew:p0049-02:unit-01`
- `haymanote-abew:p0050-01:unit-01`
- `haymanote-abew:p0063-07:unit-03`
- `haymanote-abew:p0113-03:unit-01`
- `haymanote-abew:p0116-02:unit-02`
- `haymanote-abew:p0116-02:unit-03`
- `haymanote-abew:p0121-03:unit-04`
- `haymanote-abew:p0137-01:unit-01`
- `haymanote-abew:p0172-02:unit-01`
- `haymanote-abew:p0174-03:unit-01`
- `haymanote-abew:p0178-01:unit-01`
- `haymanote-abew:p0182-01:unit-01`
- `haymanote-abew:p0184-02:unit-01`
- `haymanote-abew:p0184-05:unit-01`
- `haymanote-abew:p0192-03:unit-01`
- `haymanote-abew:p0204-01:unit-01`
- `haymanote-abew:p0214-05:unit-02`
- `haymanote-abew:p0222-01:unit-03`
- `haymanote-abew:p0222-01:unit-04`
- `haymanote-abew:p0228-09:unit-02`
- `haymanote-abew:p0234-05:unit-01`
- `haymanote-abew:p0256-03:unit-01`
- `haymanote-abew:p0258-01:unit-01`
- `haymanote-abew:p0258-02:unit-01`
- `haymanote-abew:p0262-08:unit-02`
- `haymanote-abew:p0270-02:unit-03`
- `haymanote-abew:p0276-01:unit-01`
- `haymanote-abew:p0299-02:unit-01`
- `haymanote-abew:p0308-01:unit-01`
- `haymanote-abew:p0321-04:unit-01`
- `haymanote-abew:p0321-04:unit-02`
- `haymanote-abew:p0325-01:unit-01`
- `haymanote-abew:p0325-01:unit-02`
- `haymanote-abew:p0329-02:unit-01`
- `haymanote-abew:p0332-01:unit-02`
- `haymanote-abew:p0350-03:unit-01`
- `haymanote-abew:p0352-02:unit-01`
- `haymanote-abew:p0367-01:unit-01`
- `haymanote-abew:p0371-01:unit-01`
- `haymanote-abew:p0371-05:unit-01`
- `haymanote-abew:p0407-01:unit-01`
- `haymanote-abew:p0416-02:unit-02`
- `haymanote-abew:p0424-05:unit-01`
- `haymanote-abew:p0427-01:unit-01`
- `haymanote-abew:p0475-03:unit-01`
- `haymanote-abew:p0493-01:unit-02`
- `haymanote-abew:p0518-01:unit-01`
- `haymanote-abew:p0542-01:unit-01`
- `haymanote-abew:p0565-01:unit-01`
- `haymanote-abew:p0565-02:unit-01`
- `haymanote-abew:p0584-01:unit-02`
- `haymanote-abew:p0588-01:unit-03`
- `haymanote-abew:p0588-01:unit-04`
- `haymanote-abew:p0595-02:unit-02`
- `haymanote-abew:p0595-02:unit-04`
- `haymanote-abew:p0595-02:unit-05`
- `meron:chunk-0003:unit-02`

## Limits

- 14 questions from one book. This baseline cannot show quality on meron, halewotegziabher, or new books.
- Several questions and the OCR text share OCR spellings (for example «አግዚአብሔር»).
