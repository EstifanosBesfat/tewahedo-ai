# Readings that were replaced

`halewotegziabher-picture-reading/`: the text of ህላዌ እግዚአብሔር as the app used it until 1 January 2027. A program had guessed the
letters from a picture of each page. The new text comes from the typed letters in the PDF
(`data/evaluation/reading-check-halewotegziabher-2027-01-01-report.md`).

**To bring the old reading back,** copy the files to:

| File here | Goes to |
|---|---|
| `extracted.json` | `data/extracted/halewotegziabher.json` |
| `positions.json` | `data/positions/halewotegziabher.json` |
| `chunks.json` | `data/processed/halewotegziabher.chunks.json` |
| `retrieval-units.json` | `data/processed/halewotegziabher.retrieval-units.json` |
| `retrieval-units.prepared.json` | `data/processed/halewotegziabher.retrieval-units.prepared.json` |

Then set the correction «አስንበት ዘመን» in `data/sources/corrections.json` back to `approved`, and make the search index again with
`scripts.build_live_index`. The old indexes are also kept on the laptop, in `data/vectorstore/replaced/`.
