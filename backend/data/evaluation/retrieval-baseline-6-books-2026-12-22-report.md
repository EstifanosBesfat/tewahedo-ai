# Retrieval baseline: 6-books (2026-12-22)

Read-only run of the production search path on `ground-truth-v3` (14 eligible questions; excluded: direct-01). Only the questions were embedded. The index, units, and earlier results were not modified.

Index: `data\vectorstore\bge-m3-6-books`, 974 units, books: 10commandments, meron, halewotegziabher, tselot-slides, yeniseha-hiywet, semaetinet-ayamlitachu.

| Metric | 182 units (frozen) | 6-books (this run) |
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
- `semaetinet-ayamlitachu:chunk-0023:unit-01`
- `semaetinet-ayamlitachu:chunk-0024:unit-01`
- `semaetinet-ayamlitachu:chunk-0026:unit-01`
- `semaetinet-ayamlitachu:chunk-0028:unit-01`
- `semaetinet-ayamlitachu:chunk-0029:unit-02`
- `semaetinet-ayamlitachu:chunk-0030:unit-02`
- `semaetinet-ayamlitachu:chunk-0041:unit-01`
- `semaetinet-ayamlitachu:chunk-0044:unit-02`
- `semaetinet-ayamlitachu:chunk-0045:unit-01`
- `semaetinet-ayamlitachu:chunk-0056:unit-02`
- `semaetinet-ayamlitachu:chunk-0063:unit-01`
- `semaetinet-ayamlitachu:chunk-0078:unit-01`
- `semaetinet-ayamlitachu:chunk-0087:unit-02`
- `semaetinet-ayamlitachu:chunk-0089:unit-01`
- `semaetinet-ayamlitachu:chunk-0090:unit-01`
- `semaetinet-ayamlitachu:chunk-0091:unit-01`
- `semaetinet-ayamlitachu:chunk-0092:unit-01`
- `semaetinet-ayamlitachu:chunk-0093:unit-01`
- `semaetinet-ayamlitachu:chunk-0100:unit-01`
- `semaetinet-ayamlitachu:chunk-0115:unit-01`
- `semaetinet-ayamlitachu:chunk-0143:unit-01`
- `yeniseha-hiywet:chunk-0004:unit-01`
- `yeniseha-hiywet:chunk-0006:unit-02`
- `yeniseha-hiywet:chunk-0011:unit-02`
- `yeniseha-hiywet:chunk-0012:unit-02`
- `yeniseha-hiywet:chunk-0014:unit-02`
- `yeniseha-hiywet:chunk-0021:unit-01`
- `yeniseha-hiywet:chunk-0034:unit-01`
- `yeniseha-hiywet:chunk-0039:unit-01`
- `yeniseha-hiywet:chunk-0047:unit-03`
- `yeniseha-hiywet:chunk-0056:unit-01`
- `yeniseha-hiywet:chunk-0060:unit-01`
- `yeniseha-hiywet:chunk-0063:unit-01`
- `yeniseha-hiywet:chunk-0068:unit-01`
- `yeniseha-hiywet:chunk-0071:unit-02`
- `yeniseha-hiywet:chunk-0076:unit-01`
- `yeniseha-hiywet:chunk-0134:unit-02`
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
- `yeniseha-hiywet:chunk-0155:unit-01`
- `yeniseha-hiywet:chunk-0156:unit-02`
- `yeniseha-hiywet:chunk-0163:unit-01`
- `yeniseha-hiywet:chunk-0173:unit-01`
- `yeniseha-hiywet:chunk-0177:unit-01`
- `yeniseha-hiywet:chunk-0183:unit-02`
- `yeniseha-hiywet:chunk-0187:unit-02`
- `yeniseha-hiywet:chunk-0207:unit-02`
- `yeniseha-hiywet:chunk-0208:unit-01`
- `yeniseha-hiywet:chunk-0211:unit-02`
- `yeniseha-hiywet:chunk-0217:unit-01`
- `yeniseha-hiywet:chunk-0236:unit-02`
- `yeniseha-hiywet:chunk-0246:unit-01`
- `yeniseha-hiywet:chunk-0246:unit-02`
- `yeniseha-hiywet:chunk-0247:unit-01`
- `yeniseha-hiywet:chunk-0248:unit-02`
- `yeniseha-hiywet:chunk-0249:unit-02`
- `yeniseha-hiywet:chunk-0250:unit-01`
- `yeniseha-hiywet:chunk-0259:unit-02`
- `yeniseha-hiywet:chunk-0260:unit-02`

## Limits

- 14 questions from one book. This baseline cannot show quality on meron, halewotegziabher, or new books.
- Several questions and the OCR text share OCR spellings (for example «አግዚአብሔር»).
