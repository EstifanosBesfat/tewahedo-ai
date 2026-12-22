# Retrieval baseline: candidate-7-books (2026-12-22)

Read-only run of the production search path on `ground-truth-v3` (14 eligible questions; excluded: direct-01). Only the questions were embedded. The index, units, and earlier results were not modified.

Index: `data\vectorstore\bge-m3-candidate`, 3322 units, books: 10commandments, meron, halewotegziabher, haymanote-abew, tselot-slides, yeniseha-hiywet, semaetinet-ayamlitachu.

| Metric | 182 units (frozen) | candidate-7-books (this run) |
| --- | --- | --- |
| Recall@1 | 12/14 | 12/14 |
| Recall@3 | 14/14 | 14/14 |
| Recall@5 | 14/14 | 14/14 |
| MRR@5 | 0.917 (recomputed 2026-12-17) | 0.917 |
| nDCG@5 | not recorded | 0.799 |

## By question type

| Type | Questions | Rank-1 hits | MRR@5 | nDCG@5 |
| --- | --- | --- | --- | --- |
| conceptual | 5 | 5 | 1.0 | 0.8292 |
| direct | 4 | 3 | 0.875 | 0.8467 |
| paraphrased | 5 | 4 | 0.8667 | 0.7295 |

## Rank changes against the 182-unit baseline

None. Every eligible question keeps its first relevant parent rank.

## Units from other books in the eligible top 20

- `haymanote-abew:p0018-08:unit-01`
- `haymanote-abew:p0038-04:unit-01`
- `haymanote-abew:p0049-01:unit-01`
- `haymanote-abew:p0049-01:unit-02`
- `haymanote-abew:p0050-01:unit-01`
- `haymanote-abew:p0063-07:unit-03`
- `haymanote-abew:p0113-03:unit-01`
- `haymanote-abew:p0116-02:unit-03`
- `haymanote-abew:p0137-01:unit-01`
- `haymanote-abew:p0178-01:unit-01`
- `haymanote-abew:p0182-01:unit-01`
- `haymanote-abew:p0184-02:unit-01`
- `haymanote-abew:p0184-05:unit-01`
- `haymanote-abew:p0214-05:unit-02`
- `haymanote-abew:p0222-01:unit-03`
- `haymanote-abew:p0222-01:unit-04`
- `haymanote-abew:p0228-09:unit-02`
- `haymanote-abew:p0234-05:unit-01`
- `haymanote-abew:p0256-03:unit-01`
- `haymanote-abew:p0258-02:unit-01`
- `haymanote-abew:p0270-02:unit-03`
- `haymanote-abew:p0321-04:unit-01`
- `haymanote-abew:p0321-04:unit-02`
- `haymanote-abew:p0325-01:unit-01`
- `haymanote-abew:p0325-01:unit-02`
- `haymanote-abew:p0329-02:unit-01`
- `haymanote-abew:p0367-01:unit-01`
- `haymanote-abew:p0371-01:unit-01`
- `haymanote-abew:p0407-01:unit-01`
- `haymanote-abew:p0475-03:unit-01`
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
- `semaetinet-ayamlitachu:chunk-0010:unit-02`
- `semaetinet-ayamlitachu:chunk-0011:unit-01`
- `semaetinet-ayamlitachu:chunk-0012:unit-01`
- `semaetinet-ayamlitachu:chunk-0013:unit-01`
- `semaetinet-ayamlitachu:chunk-0014:unit-01`
- `semaetinet-ayamlitachu:chunk-0015:unit-02`
- `semaetinet-ayamlitachu:chunk-0016:unit-01`
- `semaetinet-ayamlitachu:chunk-0018:unit-01`
- `semaetinet-ayamlitachu:chunk-0020:unit-01`
- `semaetinet-ayamlitachu:chunk-0024:unit-01`
- `semaetinet-ayamlitachu:chunk-0026:unit-01`
- `semaetinet-ayamlitachu:chunk-0028:unit-01`
- `semaetinet-ayamlitachu:chunk-0029:unit-02`
- `semaetinet-ayamlitachu:chunk-0030:unit-02`
- `semaetinet-ayamlitachu:chunk-0056:unit-02`
- `semaetinet-ayamlitachu:chunk-0063:unit-01`
- `semaetinet-ayamlitachu:chunk-0078:unit-01`
- `semaetinet-ayamlitachu:chunk-0089:unit-01`
- `semaetinet-ayamlitachu:chunk-0090:unit-01`
- `semaetinet-ayamlitachu:chunk-0091:unit-01`
- `semaetinet-ayamlitachu:chunk-0092:unit-01`
- `semaetinet-ayamlitachu:chunk-0093:unit-01`
- `semaetinet-ayamlitachu:chunk-0100:unit-01`
- `semaetinet-ayamlitachu:chunk-0143:unit-01`
- `yeniseha-hiywet:chunk-0006:unit-02`
- `yeniseha-hiywet:chunk-0011:unit-02`
- `yeniseha-hiywet:chunk-0021:unit-01`
- `yeniseha-hiywet:chunk-0034:unit-01`
- `yeniseha-hiywet:chunk-0039:unit-01`
- `yeniseha-hiywet:chunk-0047:unit-03`
- `yeniseha-hiywet:chunk-0056:unit-01`
- `yeniseha-hiywet:chunk-0060:unit-01`
- `yeniseha-hiywet:chunk-0068:unit-01`
- `yeniseha-hiywet:chunk-0076:unit-01`
- `yeniseha-hiywet:chunk-0098:unit-01`
- `yeniseha-hiywet:chunk-0141:unit-02`
- `yeniseha-hiywet:chunk-0144:unit-01`
- `yeniseha-hiywet:chunk-0144:unit-02`
- `yeniseha-hiywet:chunk-0145:unit-01`
- `yeniseha-hiywet:chunk-0146:unit-01`
- `yeniseha-hiywet:chunk-0147:unit-01`
- `yeniseha-hiywet:chunk-0149:unit-01`
- `yeniseha-hiywet:chunk-0151:unit-02`
- `yeniseha-hiywet:chunk-0153:unit-01`
- `yeniseha-hiywet:chunk-0153:unit-02`
- `yeniseha-hiywet:chunk-0156:unit-02`
- `yeniseha-hiywet:chunk-0163:unit-01`
- `yeniseha-hiywet:chunk-0177:unit-01`
- `yeniseha-hiywet:chunk-0207:unit-02`
- `yeniseha-hiywet:chunk-0211:unit-02`
- `yeniseha-hiywet:chunk-0217:unit-01`
- `yeniseha-hiywet:chunk-0246:unit-02`
- `yeniseha-hiywet:chunk-0247:unit-01`
- `yeniseha-hiywet:chunk-0260:unit-02`

## Limits

- 14 questions from one book. This baseline cannot show quality on meron, halewotegziabher, or new books.
- Several questions and the OCR text share OCR spellings (for example «አግዚአብሔር»).
