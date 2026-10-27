# Implementation Plan: Restore Retrieval Coverage

**Date:** 2026-10-27
**Objective:** Index meron and halewotegziabher retrieval units into BGE-M3 vector store
**Risk Level:** LOW (read-only verification first, safe upsert operations)

---

## Verified Facts

### Files Already Exist ✓
- `backend/data/processed/meron.retrieval-units.json` (6 units)
- `backend/data/processed/halewotegziabher.retrieval-units.json` (9 units)
- `backend/data/processed/meron.retrieval-units.prepared.json` (for indexing)
- `backend/data/processed/halewotegziabher.retrieval-units.prepared.json` (for indexing)

### Current State ✓
- Vector store: `backend/data/vectorstore/bge-m3-units`
- Collection: `tewahedo_bge_m3_dense_v1`
- Total vectors: 197 (182 + 15)
- 10commandments: 182 vectors (verified)
- meron + halewotegziabher: 15 vectors total (need verification)

### Verified Safety Mechanisms ✓
1. **`ChromaVectorStore.upsert()`** is idempotent - safe to rerun
2. **Document ID prefixes** isolate documents (10commandments: vs meron: vs halewotegziabher:)
3. **No deletion operations** - only adds/updates vectors
4. **URL-only chunk already filtered** - halewotegziabher:chunk-0005 excluded (quality score 35.0)

### Indexing Mechanism Verified ✓
- Script: `RetrievalService.index_document()` in `backend/app/retrieval/service.py`
- Input: `.retrieval-units.prepared.json` files
- Process: Load → Embed with BGE-M3 → Upsert to Chroma
- Output: `IndexingReport` with statistics

---

## Phase 1: Verify Current Index State (2 min, READ-ONLY)

### Objective
Determine if the 15 indexed vectors match the expected 6+9 unit IDs from files.

### What Phase 1 Does
1. Load expected unit IDs from `.retrieval-units.json` files
2. Query Chroma for existing meron/halewotegziabher vector IDs
3. Compare: identify MISSING or EXTRA or PERFECT MATCH
4. Safety check: verify 10commandments = 182 (unchanged)

### Script: `backend/scripts/verify_index_match.py`

```python
"""Compare retrieval unit files against BGE-M3 index."""
import sys
import json
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
import chromadb

# Load expected units from files
expected = {}
for doc in ["meron", "halewotegziabher"]:
    path = BACKEND_ROOT / "data" / "processed" / f"{doc}.retrieval-units.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    expected[doc] = {u["chunk_id"] for u in data["units"]}
    print(f"{doc}: {len(expected[doc])} units in file")

# Check what's in the index
client = chromadb.PersistentClient(
    path=str(BACKEND_ROOT / "data" / "vectorstore" / "bge-m3-units")
)
coll = client.get_collection("tewahedo_bge_m3_dense_v1")
indexed = set(coll.get(include=[])["ids"])

print(f"\nTotal indexed: {len(indexed)}")

# Compare
print("\n=== VERIFICATION ===")
for doc in expected:
    in_index = {id for id in indexed if id.startswith(f"{doc}:")}
    missing = expected[doc] - in_index
    extra = in_index - expected[doc]

    print(f"\n{doc}:")
    print(f"  File:  {len(expected[doc])} units")
    print(f"  Index: {len(in_index)} units")

    if not missing and not extra:
        print("  ✓ PERFECT MATCH")
    else:
        if missing:
            print(f"  ⚠ MISSING from index: {len(missing)} units")
            print(f"    Sample: {sorted(list(missing))[:3]}")
        if extra:
            print(f"  ⚠ EXTRA in index: {len(extra)} units")
            print(f"    Sample: {sorted(list(extra))[:3]}")

# Safety check: 10commandments unchanged
commandments = [i for i in indexed if i.startswith("10commandments:")]
print(f"\n10commandments: {len(commandments)} units (expect 182)")
if len(commandments) != 182:
    print("  ⚠ WARNING: 10commandments count unexpected!")
else:
    print("  ✓ 10commandments intact")

print("\n=== DECISION ===")
all_match = all(
    expected[doc] == {i for i in indexed if i.startswith(f"{doc}:")}
    for doc in expected
)
if all_match:
    print("✓ All units already indexed. Skip to Phase 3 (Testing).")
else:
    print("⚠ Gaps detected. Proceed to Phase 2 (Indexing).")
```

### Run Phase 1

```powershell
backend\.venv\Scripts\python.exe backend\scripts\verify_index_match.py
```

### Interpret Results

#### Scenario A: Perfect Match

```
meron: 6 units in file
halewotegziabher: 9 units in file
Total indexed: 197

=== VERIFICATION ===

meron:
  File:  6 units
  Index: 6 units
  ✓ PERFECT MATCH

halewotegziabher:
  File:  9 units
  Index: 9 units
  ✓ PERFECT MATCH

10commandments: 182 units (expect 182)
  ✓ 10commandments intact

=== DECISION ===
✓ All units already indexed. Skip to Phase 3 (Testing).
```

→ Action: Skip Phase 2, go directly to Phase 3 (Testing)

#### Scenario B: Gaps Detected

```
meron: 6 units in file
halewotegziabher: 9 units in file
Total indexed: 182

=== VERIFICATION ===

meron:
  File:  6 units
  Index: 0 units
  ⚠ MISSING from index: 6 units
    Sample: ['meron:chunk-0001:unit-01', ...]

halewotegziabher:
  File:  9 units
  Index: 0 units
  ⚠ MISSING from index: 9 units
    Sample: ['halewotegziabher:chunk-0001:unit-01', ...]

10commandments: 182 units (expect 182)
  ✓ 10commandments intact

=== DECISION ===
⚠ Gaps detected. Proceed to Phase 2 (Indexing).
```

→ Action: Proceed to Phase 2 (Indexing)

---

## Phase 2: Index Missing Units (5 min, WRITE)

⚠️ ONLY RUN IF PHASE 1 SHOWS GAPS OR MISMATCHES

### Objective
Embed and index meron/halewotegziabher units into BGE-M3 vector store.

### What Phase 2 Does
1. Create BGE-M3 service (connects to existing index)
2. For each document (meron, halewotegziabher):
   - Load `.retrieval-units.prepared.json`
   - Embed all unit texts with BGE-M3
   - Upsert vectors (safe: adds missing, updates existing, ignores others)
   - Report statistics

### Safety Guarantees
- **No deletions:** `upsert()` only adds or updates matching IDs
- **10commandments isolation:** Different ID prefix prevents any collision
- **Idempotent:** Safe to run multiple times
- **Token enforcement:** Will error if any unit exceeds 512 tokens (none do)

### Script: `backend/scripts/index_meron_halewote.py`

```python
"""Index meron and halewotegziabher retrieval units with BGE-M3."""
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
from app.retrieval.runtime import create_bge_m3_service

print("Creating BGE-M3 service...")
service = create_bge_m3_service()
print(f"Start count: {service.vector_store.count} vectors\n")

for doc in ["meron", "halewotegziabher"]:
    # Load the .prepared.json version (formatted for indexing)
    path = BACKEND_ROOT / "data" / "processed" / f"{doc}.retrieval-units.prepared.json"
    print(f"Indexing {doc}...")
    print(f"  Source: {path.name}")

    report = service.index_document(path)

    print(f"  Requested: {report.requested_chunks} chunks")
    print(f"  Indexed:   {report.indexed_chunks} chunks")
    print(f"  New total: {report.collection_count} vectors")

    if report.over_limit_chunks:
        print(f"  ⚠ {len(report.over_limit_chunks)} chunks over token limit!")
        for item in report.over_limit_chunks[:3]:
            print(f"    {item.identifier}: {item.token_length} tokens")
    print()

print(f"End count: {service.vector_store.count} vectors ✓")
print("\nRerun Phase 1 to verify complete indexing.")
```

### Run Phase 2

```powershell
backend\.venv\Scripts\python.exe backend\scripts\index_meron_halewote.py
```

### Expected Output

```
Creating BGE-M3 service...
Start count: 182 vectors

Indexing meron...
  Source: meron.retrieval-units.prepared.json
  Requested: 6 chunks
  Indexed:   6 chunks
  New total: 188 vectors

Indexing halewotegziabher...
  Source: halewotegziabher.retrieval-units.prepared.json
  Requested: 9 chunks
  Indexed:   9 chunks
  New total: 197 vectors

End count: 197 vectors ✓

Rerun Phase 1 to verify complete indexing.
```

### Verify Phase 2 Success

```powershell
backend\.venv\Scripts\python.exe backend\scripts\verify_index_match.py
```

Expected: All documents show "✓ PERFECT MATCH"

---

## Phase 3: Functional Testing (15 min, READ-ONLY)

### Objective
Verify that questions about meron and halewotegziabher retrieve units and generate answers.

### Test 3.1: Sample Questions

Test meron:

```powershell
backend\.venv\Scripts\python.exe backend\scripts\answer_question.py "ሜሮን ምንድን ነዉ?"
```

Expected output:

```
model: gemini-3.5-flash
abstained: False
ሜሮን ማለት ቅዱስ ቅብዕ ነዉ። «ሜሮን» ቃሉ ግሪክ ሲሆን ትርጉሙም ቅብዕ ማለት ነዉ።
citation: meron:chunk-0001:unit-01 meron pages 1-1 role supports_answer
```

Key check: `abstained: False` and citation starts with `meron:`

Test halewotegziabher:

```powershell
backend\.venv\Scripts\python.exe backend\scripts\answer_question.py "«አግዚአብሔር» የሚለው ስም ትርጉሙ ምንድን ነው?"
```

Expected output:

```
model: gemini-3.5-flash
abstained: False
አግዚአብሔር የሚለው የባሕርይ ስም ነው። ትርጉሙም ዓለምን ፈጥሮ የሚገዛ ማለት ነው።
citation: halewotegziabher:chunk-0001:unit-01 halewotegziabher pages 1-1 role supports_answer
```

Key check: `abstained: False` and citation starts with `halewotegziabher:`

Test 10commandments (unchanged):

```powershell
backend\.venv\Scripts\python.exe backend\scripts\answer_question.py "ሁለተኛው ትእዛዝ ምን ይላል?"
```

Expected: Still works with citations from `10commandments:chunk-0022`

### Test 3.2: Full 20-Question Evaluation

Command:

```powershell
backend\.venv\Scripts\python.exe backend\scripts\answer_review_set.py
```

What it does:

- Loads 20 questions from `manual-review-questions-20.json`
- Runs each through live retrieval + Gemini
- Saves answers to `manual-review-questions-20-gemini.json`
- Can resume: Skips questions with existing answers
- Rate limiting: 60-second pause between Gemini calls (free tier)

Expected results:

| Category | Question IDs | Before | After | Change |
| --- | --- | --- | --- | --- |
| Out-of-scope | set20-outside-01 to 05 | 5/5 ✓ | 5/5 ✓ | Unchanged |
| 10commandments | direct-01, 02; paraphrased-01, 02; logical-01, 02 | 5/6 | 5/6 | Unchanged |
| meron | direct-03, paraphrased-03, logical-03 | 0/3 ❌ | 2-3/3 ✅ | Fixed |
| halewotegziabher | direct-04, paraphrased-04, logical-04 | 0/3 ❌ | 2-3/3 ✅ | Fixed |
| meron (other) | direct-05, paraphrased-05, logical-05 | 0/3 ❌ | 2-3/3 ✅ | Fixed |
| TOTAL | All 20 questions | 11/20 | 17-20/20 | +6 to +9 |

Success threshold: ≥17/20 (85%)

### Review Results

Check `manual-review-questions-20-gemini.json`:

For previously-abstaining questions, verify:

- `"abstained": false` (was true)
- `"abstention_code": "none"` (was `"missing_evidence"`)
- `"cited_parent_chunk_ids"` contains `meron:` or `halewotegziabher:` IDs
- `"answer_text"` has substantive Amharic content (not generic abstention message)

---

## Phase 4: Quality Assurance (5 min, READ-ONLY)

### Check 4.1: Token Lengths (Pre-verified)

Already enforced during unit generation:

- meron: max 414 tokens, limit 448 ✓
- halewotegziabher: max 385 tokens, limit 448 ✓

No action needed - built into unit files.

### Check 4.2: URL-only Chunk Exclusion

Verify the URL-only page (halewotegziabher page 3) was filtered out:

```powershell
backend\.venv\Scripts\python.exe -c "import json; d=json.load(open('backend/data/processed/halewotegziabher.retrieval-units.json',encoding='utf-8')); urls=[u for u in d['units'] if 'www.ethiopianorthodox.org' in u['text']]; print(f'URL-only units: {len(urls)}'); print('Expected: 0')"
```

Expected output:

```
URL-only units: 0
Expected: 0
```

This confirms `halewotegziabher:chunk-0005` was correctly excluded.

### Check 4.3: Final Index Statistics

Command:

```powershell
backend\.venv\Scripts\python.exe backend\scripts\check_index_status.py
```

Expected output:

```
Total vectors in collection 'tewahedo_bge_m3_dense_v1': 197

Document distribution:
  10commandments: 182 units
  halewotegziabher: 9 units
  meron: 6 units

Extraction methods:
  ocr: 196 units
  pymupdf: 1 units
```

Verification:

- Total: 197 = 182 + 9 + 6 ✓
- 10commandments: 182 (unchanged) ✓
- Balanced distribution ✓

---

## Success Criteria

### Must Pass (Required)
- Phase 1 verification completed
- 10commandments count: 182 vectors (unchanged)
- Sample meron question: `abstained: False`, cites meron
- Sample halewotegziabher question: `abstained: False`, cites halewotegziabher
- Sample 10commandments question: still works (unchanged)

### Should Pass (Target)
- Full evaluation: ≥17/20 success (currently 11/20)
- meron questions: ≥2/3 success (currently 0/3)
- halewotegziabher questions: ≥4/6 success (currently 0/6)
- No URL-only units in index

### Nice to Have (Stretch)
- Evaluation: 19-20/20 (near perfect)
- All meron/halewotegziabher: 9/9 success

---

## Timeline

| Phase | Duration | Type | Can Pause? |
| --- | --- | --- | --- |
| 1. Verification | 2 min | Read-only | ✓ Yes |
| 2. Indexing | 5 min | Write | ⚠️ Best not to |
| 3. Testing | 15 min | Read-only | ✓ Yes (eval resumes) |
| 4. QA | 5 min | Read-only | ✓ Yes |
| **Total** | **27 min** | | |

---

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Units already indexed | HIGH | None | Phase 1 detects; skip Phase 2 |
| Modify 10commandments | VERY LOW | High | Different ID prefix; Phase 1 checks |
| Gemini rate limit | MEDIUM | Low | 60s delays; resume capability |
| Partial failure | LOW | Low | Upsert is idempotent |

---

## Troubleshooting

**Q: Phase 1 shows "EXTRA" units in index**
A: Note the IDs. If they're valid unit IDs from files, harmless. Phase 2 reconciles.

**Q: Phase 2 reports "over token limit"**
A: Check which units. None should exceed 448 tokens based on file inspection.

**Q: Sample questions still abstain after Phase 2**
A: Check retrieval logs. May be similarity score issue (separate from indexing).

**Q: 10commandments count changes**
A: STOP. Investigate immediately. Count must stay 182.

---

## Next Steps

1. Create Phase 1 script: Copy code above into `verify_index_match.py`
2. Run Phase 1: Execute verification
3. Report results: "PERFECT MATCH" or "GAPS DETECTED"
4. Decision point: Skip to Phase 3 or run Phase 2 based on Phase 1 output

**Status:** Ready for Phase 1 Verification
**Next Action:** Create and run `verify_index_match.py`
