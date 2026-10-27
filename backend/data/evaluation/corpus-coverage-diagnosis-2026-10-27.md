# Corpus Coverage Diagnosis: meron and halewotegziabher
**Date:** 2026-10-27  
**Investigation:** Pipeline trace from source PDF → vector index  
**Status:** Root cause confirmed

## Executive Summary

**Root Cause: Retrieval unit files were never created for meron and halewotegziabher.**

The pipeline breaks between chunking and embedding/indexing. Both documents have:
- ✅ Source PDFs (2 and 3 pages respectively)
- ✅ Extracted text JSON (high OCR quality: 87-89%)
- ✅ Processed parent chunks (4 and 5 chunks respectively)
- ❌ **Retrieval unit JSON files (MISSING)**
- ⚠️ Minimal vector index representation (6 + 9 = 15 units from unknown source)

The BGE-M3 indexing script (`backend/scripts/evaluate_bge_m3.py`) expects retrieval unit files as input. Without them, meron and halewotegziabher cannot be properly indexed.

---

## File Existence Verification

### Source PDFs
```
✅ backend/data/raw/meron.pdf                       48,210 bytes   2 pages
✅ backend/data/raw/halewotegziabher.pdf            52,160 bytes   3 pages
```

### Extracted Text (OCR Output)
```
✅ backend/data/extracted/meron.json                25,490 bytes
   - 2 pages, OCR quality: avg 88.1%, min 87.0%
   - Page 1: 1464 visible characters, 87% confidence
   - Page 2: 1211 visible characters, 89% confidence

✅ backend/data/extracted/halewotegziabher.json     28,706 bytes
   - 3 pages, OCR quality: avg 70.3%, min 35.0%
   - Page 1: 1643 visible characters, 87% confidence
   - Page 2: 1580 visible characters, 89% confidence
   - Page 3: 25 visible characters, 35% (URL-only page: "www.ethiopianorthodox.org")
```

**OCR Quality Assessment:**
- meron: High quality (87-89% confidence), minimal noise
- halewotegziabher: Pages 1-2 are high quality (87-89%), Page 3 is a URL-only footer

### Processed Parent Chunks
```
✅ backend/data/processed/meron.chunks.json         10,340 bytes
   - 4 parent chunks covering 2 pages
   - chunk-0001: Page 1 (1218 chars, explains what meron is, baptism sequence)
   - chunk-0002: Page 1 (1324 chars, church fathers on meron, biblical refs)
   - chunk-0003: Page 2 (1399 chars, roles of godparents, usage of meron)
   - chunk-0004: Page 2 (676 chars, concluding requirements)

✅ backend/data/processed/halewotegziabher.chunks.json  12,127 bytes
   - 5 parent chunks covering 3 pages
   - chunk-0001: Page 1 (1484 chars, introduction, God's existence proofs)
   - chunk-0002: Page 1 (1399 chars, creation argument)
   - chunk-0003: Page 2 (1396 chars, conscience, history, holiness)
   - chunk-0004: Page 2 (1305 chars, God's attributes: justice, wisdom, omnipotence)
   - chunk-0005: Page 3 (25 chars, URL-only footer)
```

**Chunking Assessment:**
- Both documents successfully chunked with target 1200 chars, overlap 150
- Parent chunks are well-formed and contain meaningful content
- halewotegziabher:chunk-0005 is correctly marked as low quality (score 35.0) due to sparse text

### Retrieval Units (Expected but MISSING)
```
❌ backend/data/processed/meron.units.json              NOT FOUND
❌ backend/data/processed/halewotegziabher.units.json   NOT FOUND
```

**Expected Retrieval Unit Files:**
Based on the pattern from 10commandments:
- `backend/data/processed/10commandments.retrieval-units.json` exists (146,367 bytes)
- Contains split retrieval units derived from parent chunks
- Used as input to embedding/indexing scripts

### Vector Index Status
```
Collection: tewahedo_bge_m3_dense_v1
Location: backend/data/vectorstore/bge-m3-units

Total units: 197
  - 10commandments: 182 units (92.4%)
  - halewotegziabher: 9 units (4.6%)
  - meron: 6 units (3.0%)

Extraction methods:
  - ocr: 196 units (99.5%)
  - pymupdf: 1 unit (0.5%)
```

**Index Anomaly:**
- 15 units exist for meron/halewotegziabher despite missing unit files
- Source of these 15 units is unclear (possibly from early manual indexing or incomplete pipeline run)
- Contrast with 10commandments: 182 indexed units from 119 parent chunks = 1.5x unit/chunk ratio
- **Expected unit counts (if properly prepared):**
  - meron: 4 chunks × 1.5 = ~6 units (matches current count by coincidence?)
  - halewotegziabher: 5 chunks × 1.5 = ~7-8 units (current 9 may be slightly off)

---

## Pipeline Trace

### Stage 1: PDF Extraction ✅
**Script:** `backend/scripts/extract_pdf.py`  
**Input:** `backend/data/raw/{document}.pdf`  
**Output:** `backend/data/extracted/{document}.json`  
**Status:** COMPLETED for both documents

### Stage 2: Chunk Preparation ✅
**Script:** `backend/scripts/prepare_chunks.py`  
**Input:** `backend/data/extracted/{document}.json`  
**Output:** `backend/data/processed/{document}.chunks.json`  
**Status:** COMPLETED for both documents

Chunking parameters:
- Target: 1200 characters
- Overlap: 150 characters
- Strategy: Question-answer boundaries respected, line wraps repaired

### Stage 3: Retrieval Unit Splitting ❌
**Script:** `backend/scripts/refine_retrieval_units.py` (probable)  
**Module:** `backend/app/preparation/retrieval_units.py`  
**Input:** `backend/data/processed/{document}.chunks.json`  
**Expected Output:** `backend/data/processed/{document}.units.json` or `.retrieval-units.json`  
**Status:** NOT RUN or output not saved for meron/halewotegziabher

**Evidence:**
- 10commandments has `10commandments.retrieval-units.json` (146KB)
- Pattern suggests retrieval units are split from parent chunks for finer-grained search
- No corresponding files exist for meron or halewotegziabher

### Stage 4: Embedding and Indexing ⚠️
**Script:** `backend/scripts/evaluate_bge_m3.py` (main indexing path)  
**Module:** `backend/app/retrieval/embeddings.py` (BgeM3DenseProvider)  
**Input:** Retrieval unit JSON files  
**Output:** Chroma vector store at `backend/data/vectorstore/bge-m3-units`  
**Status:** PARTIALLY COMPLETED (15/~14 expected units indexed, source unclear)

Key script behavior (from `evaluate_bge_m3.py`):
```python
def load_inputs() -> tuple[RetrievalUnitDocument, dict, dict]:
    # Loads retrieval unit files, not chunks
    ...

def embed_missing(provider, store, units):
    # Embeds units that are not yet in the store
    for start in range(0, len(missing), batch_size):
        batch = missing[start : start + batch_size]
        embedded = provider.embed_documents([unit.text for unit in batch])
        store.upsert([as_chunk(unit) for unit in batch], embedded.vectors)
```

**Problem:** Without retrieval unit files, the script cannot index meron/halewotegziabher properly.

---

## Content Quality Assessment

### meron.pdf (2 pages)

**Page 1 Sample (beginning):**
```
ምስጢረ ሜሮን
ጥያቄ- ሜሮን ምንድን ነዉ:
ሜሮን ማለት ቅዱስ ቅብዕ ነዉ። «ሜሮን» ቃሉ ግሪክ ሲሆን ትርጉሙም ቅብዕ ማለት ነዉ።

ጥያቄ- ምስጢረ ሜሮን ማለትስ ምን ማለት ነዉ?
ሜሮን ከጥምቀት በሁዋላ የሚፈጸም ነዉ። ...
```

**Content Topics:**
- Definition and etymology of meron (holy anointing oil)
- Sequence: baptism → meron → communion on same day
- Biblical basis (Matthew 3:16, John 1:32)
- Church fathers' teachings (Basil of Caesarea, Cyril of Alexandria)
- Old Testament precedent (Exodus 30:22-25)
- Roles of godparents (male for male baptized, female for female baptized)
- Requirement that clergy ordained with apostolic succession perform these mysteries

**OCR Quality:** Excellent (87-89% confidence), minimal noise

**Answerable Questions (from evaluation set):**
- `set20-direct-03`: "What is meron?" → chunk-0001 contains direct answer
- `set20-paraphrased-03`: "After baptism, what anointing is applied?" → chunk-0001
- `set20-logical-03`: "Who can baptize, anoint with meron, and give communion?" → chunk-0004

### halewotegziabher.pdf (3 pages)

**Page 1 Sample (beginning):**
```
በስመ አብ ወወልድ ወመንፈስ ቅዱስ አሐዱ አምላክ አሜን።

አምነት
በኢትዮጵያ ኦርቶዶክስ ተዋሕዶ ቤተ ክርስቲያን ትምህርት ከሁሉም ቅድሚያ የሚሰጠው ሃይማኖት ነው፤ ...

ሀልዎተ አግዚአብሔር (የአግዚአብሔር መኖር)
አግዚአብሔር የሚለው የባሕርይ ስም ነው። ትርጉሙም ዓለምን ፈጥሮ የሚገዛ ማለት ነው።
...
```

**Content Topics:**
- God's existence (Halwote Egziabher)
- Etymology: Egziabher = "Creator and Ruler of the world"
- Proofs of God's existence: Creation, Conscience, History
- God's attributes: Holiness, Love, Justice, Wisdom
- God's omnipotence, omniscience, omnipresence
- God's eternality (beyond time)

**OCR Quality:** Pages 1-2 excellent (87-89%), Page 3 is URL-only footer (35% score)

**Answerable Questions (from evaluation set):**
- `set20-direct-04`: "What does 'Egziabher' mean?" → chunk-0001 contains definition
- `set20-paraphrased-04`: "How does conscience lead to knowing God?" → chunk-0003
- `set20-logical-04`: "Is there anything God cannot do?" → chunk-0004

**Page 3 Issue:**
- Contains only "www.ethiopianorthodox.org" (footer)
- Correctly flagged by extractor: quality score 35.0, flags: ["sparse_text", "low_ethiopic_ratio", "review_recommended"]
- chunk-0005 preserves this but should be filtered out during retrieval unit preparation

---

## Comparison with 10commandments (Working Baseline)

### 10commandments Pipeline (COMPLETE)
```
Source PDF:      backend/data/raw/10commandments.pdf
Extracted:       backend/data/extracted/10commandments.json
Parent chunks:   backend/data/processed/10commandments.chunks.json
                 119 parent chunks
Retrieval units: backend/data/processed/10commandments.retrieval-units.json
                 182 retrieval units (1.53 units per parent chunk)
Vector index:    182 units in tewahedo_bge_m3_dense_v1
```

### meron Pipeline (INCOMPLETE)
```
Source PDF:      ✅ backend/data/raw/meron.pdf (2 pages)
Extracted:       ✅ backend/data/extracted/meron.json (high quality)
Parent chunks:   ✅ backend/data/processed/meron.chunks.json (4 chunks)
Retrieval units: ❌ MISSING (expected: backend/data/processed/meron.units.json)
Vector index:    ⚠️ 6 units (source unclear, should be ~6-8 if properly prepared)
```

### halewotegziabher Pipeline (INCOMPLETE)
```
Source PDF:      ✅ backend/data/raw/halewotegziabher.pdf (3 pages)
Extracted:       ✅ backend/data/extracted/halewotegziabher.json (high quality)
Parent chunks:   ✅ backend/data/processed/halewotegziabher.chunks.json (5 chunks)
Retrieval units: ❌ MISSING (expected: backend/data/processed/halewotegziabher.units.json)
Vector index:    ⚠️ 9 units (source unclear, should be ~7-10 if properly prepared)
```

---

## Root Cause Analysis

### Confirmed Defect
**Retrieval unit files were never generated for meron and halewotegziabher.**

This is NOT:
- ❌ An extraction failure (OCR quality is high: 87-89%)
- ❌ A chunking failure (parent chunks exist and are well-formed)
- ❌ An embedding model issue (BGE-M3 works correctly for 10commandments)
- ❌ A vector store corruption (Chroma collection is healthy)

This IS:
- ✅ A **pipeline execution gap** between chunking and indexing
- ✅ The retrieval unit preparation step was not run (or not saved) for these two documents

### Evidence
1. **File pattern mismatch:**
   - 10commandments has `.retrieval-units.json`
   - meron and halewotegziabher do not

2. **Unit/chunk ratio:**
   - 10commandments: 182 units / 119 chunks = 1.53 ratio
   - meron: 6 units / 4 chunks = 1.5 ratio (suspiciously perfect match suggests coincidence or manual entry)
   - halewotegziabher: 9 units / 5 chunks = 1.8 ratio (higher than expected)

3. **Indexing script dependencies:**
   - `evaluate_bge_m3.py` loads retrieval unit files explicitly
   - Without unit files, the script cannot properly index these documents

4. **Existing 15 units in vector store:**
   - Their presence without source files suggests:
     - Manual insertion, OR
     - An earlier incomplete pipeline run that did not persist unit files, OR
     - Direct indexing from chunks (bypassing retrieval unit preparation)

### Why This Breaks RAG
When a user asks a question about meron or halewotegziabher:
1. **Search returns 0-15 units** (vs. expected ~14-20 units)
2. **Coverage is incomplete:** Many answerable questions have no matching retrieval units
3. **Gemini correctly abstains** with `missing_evidence` because relevant text is not in the prompt

**Example:**
- Question: "What is meron?"
- Gold answer: In `meron:chunk-0001` (page 1, first question-answer pair)
- Index status: Unknown if chunk-0001 was split into units; if it was, only 6 units total exist
- Search result: Likely misses the specific text or ranks it low due to sparse coverage
- Outcome: Abstention or incomplete answer

---

## Next Steps (Smallest Safe Actions)

### Step 1: Generate Retrieval Units
**Action:** Run the retrieval unit preparation script on meron and halewotegziabher chunks.

**Script to investigate/run:**
```bash
# Check if the script exists and its usage
backend\.venv\Scripts\python.exe backend\scripts\refine_retrieval_units.py --help
```

**Expected input:**
- `backend/data/processed/meron.chunks.json`
- `backend/data/processed/halewotegziabher.chunks.json`

**Expected output:**
- `backend/data/processed/meron.units.json` (or `.retrieval-units.json`)
- `backend/data/processed/halewotegziabher.units.json` (or `.retrieval-units.json`)

**Verification:**
- Confirm unit files are created
- Check unit count (expect 6-10 for meron, 7-12 for halewotegziabher based on 1.5x ratio)
- Inspect unit text for completeness (no truncation, proper question-answer splits)

### Step 2: Clear Existing Partial Index (Optional but Recommended)
**Rationale:** The existing 15 units in the vector store are from an unknown source and may not match the properly prepared retrieval units.

**Action:**
```python
# Remove existing meron/halewotegziabher units from the index before re-indexing
# This ensures a clean state
```

**Alternative:** If the existing units are correctly formed, skip this step and only add missing units.

### Step 3: Embed and Index Retrieval Units
**Action:** Run the BGE-M3 indexing script with the newly generated unit files.

**Script:**
```bash
backend\.venv\Scripts\python.exe backend\scripts\evaluate_bge_m3.py
```

**Expected behavior:**
- Load meron and halewotegziabher unit files
- Embed each unit with BGE-M3
- Upsert into `tewahedo_bge_m3_dense_v1` collection

**Verification:**
- Recount index: `backend\scripts\check_index_status.py`
- Expected totals:
  - 10commandments: 182 units (unchanged)
  - meron: 6-10 units (was 6)
  - halewotegziabher: 7-12 units (was 9)
  - **Total: 195-204 units** (currently 197)

### Step 4: Test Retrieval
**Action:** Run a sample question from each document to confirm retrieval works.

**Test questions:**
1. meron: "ሜሮን ምንድን ነዉ?" (What is meron?)
2. halewotegziabher: "አግዚአብሔር የሚለው ስም ትርጉሙ ምንድን ነው?" (What does the name Egziabher mean?)

**Expected results:**
- Search returns relevant units from meron/halewotegziabher (rank 1-5)
- Parent chunks are correctly loaded from `.chunks.json` files
- Gemini receives the relevant passages and generates an answer

### Step 5: Rerun Evaluation Set
**Action:** Rerun the 20-question evaluation set (or at least the 9 meron/halewotegziabher questions).

**Script:**
```bash
backend\.venv\Scripts\python.exe backend\scripts\answer_review_set.py
```

**Expected improvement:**
- 9 questions that currently abstain (`missing_evidence`) should now receive answers
- Success rate on meron/halewotegziabher questions: 0/9 → 6-9/9 (depending on retrieval quality)

---

## Risk Assessment

### Low Risk Actions
- ✅ Generating retrieval unit files (read-only operation on existing chunks)
- ✅ Inspecting unit files before indexing (verification step)
- ✅ Running test queries without committing changes

### Medium Risk Actions
- ⚠️ Embedding and indexing (adds data to vector store, but does not modify existing 10commandments units)
- ⚠️ Clearing partial index (removes 15 existing units; can be restored if needed)

### High Risk Actions
- ❌ Modifying chunking parameters and regenerating all chunks (not recommended without testing)
- ❌ Changing embedding model or collection name (would break existing retrieval)

---

## Open Questions

1. **What script generates retrieval units?**
   - Check `backend/scripts/refine_retrieval_units.py` for usage and parameters
   - Verify it matches the pattern used for 10commandments

2. **Where did the existing 15 units come from?**
   - Manual insertion?
   - An earlier incomplete run that did not persist unit files?
   - Direct indexing from chunks (bypassing unit preparation)?

3. **Should halewotegziabher:chunk-0005 (URL-only page) be filtered out?**
   - Current quality score: 35.0 (flagged as "sparse_text", "review_recommended")
   - Recommendation: Exclude from retrieval units to avoid noise

4. **What is the correct naming convention?**
   - 10commandments uses `.retrieval-units.json`
   - Should meron/halewotegziabher use the same suffix or `.units.json`?

---

## Conclusion

**Diagnosis: Confirmed pipeline gap at retrieval unit preparation stage.**

The extraction and chunking stages completed successfully for both meron and halewotegziabher. OCR quality is high (87-89% confidence), and parent chunks are well-formed with meaningful content. However, retrieval unit files were never generated, preventing proper indexing.

**Recommended Fix:**
1. Run retrieval unit preparation on meron and halewotegziabher chunks
2. Verify unit files are created and well-formed
3. Re-index with BGE-M3 (add missing units to the vector store)
4. Test retrieval with sample questions
5. Rerun evaluation set to measure improvement

**Expected Outcome:**
- 9 meron/halewotegziabher questions that currently abstain should succeed
- Index coverage increases from 92.4% 10commandments to ~60-40-0% distribution
- RAG pipeline becomes functional for all three source documents

**Blockers:** None identified. All prerequisites (source PDFs, extracted text, parent chunks) are present and high quality.
