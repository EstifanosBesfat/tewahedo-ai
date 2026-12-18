# Embedding a book on a free GPU

On the laptop CPU, BGE-M3 embeds about 5–12 retrieval units a minute, so a
600-page book (~2,400 units) takes hours. A free GPU notebook (Kaggle or
Google Colab) does it in minutes. The vectors come back and are imported only
after this computer re-embeds a sample and gets the same result.

Check the current free-GPU limits on Kaggle and Colab yourself; they change.

## 1. Export the units (on the laptop)

From `backend/`, after `scripts/build_book_units.py <book>`:

```powershell
.\.venv\Scripts\python.exe scripts\export_units.py haymanote-abew
```

This writes `data/exports/haymanote-abew-units.jsonl` and
`haymanote-abew-manifest.json`. Upload the `.jsonl` file to the notebook.

## 2. Embed in the notebook (GPU on)

Use the same model revision as the local index. Do not add a prompt or
instruction, and keep `normalize_embeddings=True`.

```python
!pip -q install "sentence-transformers==6.2.0"

import json
import numpy as np
from sentence_transformers import SentenceTransformer

BOOK = "haymanote-abew"
model = SentenceTransformer(
    "BAAI/bge-m3",
    revision="5617a9f61b028005a4858fdac845db406aefb181",
    device="cuda",
)
units = [json.loads(line) for line in open(f"{BOOK}-units.jsonl", encoding="utf-8")]
vectors = model.encode(
    [u["text"] for u in units],
    batch_size=32,
    normalize_embeddings=True,
    convert_to_numpy=True,
    show_progress_bar=True,
)
np.save(f"{BOOK}-vectors.npy", vectors.astype("float32"))
json.dump([u["id"] for u in units], open(f"{BOOK}-ids.json", "w", encoding="utf-8"))
```

Download `haymanote-abew-vectors.npy` and `haymanote-abew-ids.json` into
`backend/data/exports/`.

## 3. Import with checks (on the laptop)

Stop `scripts/build_candidate_index.py` first if it is running; two
processes must not write the same index.

```powershell
.\.venv\Scripts\python.exe scripts\import_vectors.py haymanote-abew
```

The import is refused, with nothing written, when:

- the units changed after export (export and embed again),
- the ids are not exactly the book's units,
- a vector has the wrong size or is not normalized,
- a local spot check of 8 units differs from the GPU vectors
  (cosine below 0.999), which means a different model, revision, or setting.

Then evaluate the candidate index:

```powershell
.\.venv\Scripts\python.exe scripts\freeze_retrieval_baseline.py --store data\vectorstore\bge-m3-candidate --books haymanote-abew --label candidate-4-books
.\.venv\Scripts\python.exe scripts\check_questions.py data\evaluation\haymanote-abew-draft-questions.json --store data\vectorstore\bge-m3-candidate
```
