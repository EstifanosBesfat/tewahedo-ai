# Dense and hybrid retrieval experiment

Offline comparison on the current 197-unit BGE-M3 index. Production search, the prompt, the embedding model, and the index were not modified. No Gemini or Groq request was sent.

## Protocol

- Question set: `amharic_retrieval_questions.json`.
- Supporting parents: `ground-truth-v3.json`. `direct-01` stays out of the denominator.
- Dense scores are the current index cosine similarities, `1 - distance`.
- Lexical scores are Lucene BM25 with k1=1.2 and b=0.75. Tokens are surface forms. There is no stemmer.
- Hybrid order is Reciprocal Rank Fusion, `1 / (60 + rank)`, summed across the dense list and the BM25 list. Raw scores are not added. k=60 is the published default and was not tuned.
- Both lists contain every indexed unit, so a relevant parent is not dropped before fusion.
- Parent order is the existing first-unique-parent collapse.
- Recall@K is a hit when any labeled supporting parent is inside the first K parents.
- The final prompt is `select_prompt_passages` on the first 5 parents. That selector keeps at most 3 whole passages.
- The live answer path still searches 20 units and collapses those to 5 parents. Its Recall@3 and Recall@5 are reported separately. Recall@10 is not defined on a five-parent list.

## Comparison

| Method | Recall@3 | Recall@5 | Recall@10 | Theft parent rank | Theft passage in final three |
| --- | --- | --- | --- | --- | --- |
| Dense-only BGE-M3 | 14/14 (100.0%) | 14/14 (100.0%) | 14/14 (100.0%) | 7 | no |
| Hybrid RRF | 12/14 (85.7%) | 13/14 (92.9%) | 14/14 (100.0%) | 1 | yes |

Lexical BM25 alone, on the same parent protocol: Recall@3 10/14 (71.4%), Recall@5 12/14 (85.7%), Recall@10 13/14 (92.9%). It is not a candidate for the production path; it shows what the fusion is combining.

Current dense answer pool (top 20 units, five parents): Recall@3 14/14 (100.0%), Recall@5 14/14 (100.0%).
Questions whose first five broad dense parents match that production list: 15/15.
Questions whose top-20 query matches the first 20 of the full query: 15/15.

## Official questions

| Question | Eligible | Dense rank | Hybrid rank | Dense@3 | Hybrid@3 | Dense@5 | Hybrid@5 | Dense@10 | Hybrid@10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| direct-01 | no | none | none | miss | miss | miss | miss | miss | miss |
| direct-02 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| direct-03 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| direct-04 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| direct-05 | yes | 2 | 2 | hit | hit | hit | hit | hit | hit |
| paraphrased-01 | yes | 1 | 8 | hit | miss | hit | miss | hit | hit |
| paraphrased-02 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| paraphrased-03 | yes | 3 | 5 | hit | miss | hit | hit | hit | hit |
| paraphrased-04 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| paraphrased-05 | yes | 1 | 3 | hit | hit | hit | hit | hit | hit |
| conceptual-01 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| conceptual-02 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| conceptual-03 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| conceptual-04 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |
| conceptual-05 | yes | 1 | 1 | hit | hit | hit | hit | hit | hit |

### Supporting parent ranks

| Question | Supporting parent | Dense rank | Hybrid rank |
| --- | --- | --- | --- |
| direct-02 | `10commandments:chunk-0031` | 2 | 2 |
| direct-02 | `10commandments:chunk-0032` | 1 | 1 |
| direct-03 | `10commandments:chunk-0040` | 1 | 1 |
| direct-04 | `10commandments:chunk-0045` | 1 | 1 |
| direct-04 | `10commandments:chunk-0047` | 2 | 4 |
| direct-05 | `10commandments:chunk-0085` | 6 | 3 |
| direct-05 | `10commandments:chunk-0089` | 2 | 2 |
| paraphrased-01 | `10commandments:chunk-0009` | 1 | 18 |
| paraphrased-01 | `10commandments:chunk-0010` | 2 | 8 |
| paraphrased-02 | `10commandments:chunk-0033` | 4 | 2 |
| paraphrased-02 | `10commandments:chunk-0034` | 1 | 1 |
| paraphrased-03 | `10commandments:chunk-0058` | 3 | 5 |
| paraphrased-03 | `10commandments:chunk-0059` | 16 | 10 |
| paraphrased-04 | `10commandments:chunk-0063` | 1 | 1 |
| paraphrased-04 | `10commandments:chunk-0064` | 4 | 2 |
| paraphrased-05 | `10commandments:chunk-0101` | 7 | 4 |
| paraphrased-05 | `10commandments:chunk-0102` | 1 | 3 |
| conceptual-01 | `10commandments:chunk-0002` | 1 | 1 |
| conceptual-02 | `10commandments:chunk-0005` | 10 | 7 |
| conceptual-02 | `10commandments:chunk-0106` | 1 | 1 |
| conceptual-03 | `10commandments:chunk-0034` | 3 | 2 |
| conceptual-03 | `10commandments:chunk-0035` | 1 | 1 |
| conceptual-04 | `10commandments:chunk-0012` | 5 | 2 |
| conceptual-04 | `10commandments:chunk-0013` | 1 | 1 |
| conceptual-05 | `10commandments:chunk-0019` | 1 | 1 |

## Theft question

- Question id: `set20-paraphrased-02`.
- Label source: `backend/data/evaluation/manual-review-questions-20.json` (awaiting_human_review). This question is not in the 14-question denominator.
- Supporting parent: `10commandments:chunk-0076`.

The dense, lexical, and hybrid ranks use the full unit pool. The production column is the live top-20 search after it is cut to five parents. Parent tables show the first 12 parents and the supporting parent when it ranks lower. The JSON file stores every collapsed parent for this question.

### Where the supporting parent goes

| Stage | Dense | Lexical | Hybrid | Production passage list |
| --- | --- | --- | --- | --- |
| Unit rank | 9 | 1 | 1 | 9 |
| Parent rank | 7 | 1 | 1 | none |
| In five-parent list | no | yes | yes | no |
| In final three | no | yes | yes | no |

### Dense units

| Rank | Unit | Parent | Score |
| --- | --- | --- | --- |
| 1 | `10commandments:chunk-0056:unit-02` | `10commandments:chunk-0056` | 0.58578598 |
| 2 | `10commandments:chunk-0057:unit-01` | `10commandments:chunk-0057` | 0.57631755 |
| 3 | `10commandments:chunk-0092:unit-02` | `10commandments:chunk-0092` | 0.54948264 |
| 4 | `10commandments:chunk-0082:unit-01` | `10commandments:chunk-0082` | 0.54931581 |
| 5 | `10commandments:chunk-0092:unit-01` | `10commandments:chunk-0092` | 0.54881644 |
| 6 | `10commandments:chunk-0080:unit-02` | `10commandments:chunk-0080` | 0.54371721 |
| 7 | `10commandments:chunk-0056:unit-01` | `10commandments:chunk-0056` | 0.53581309 |
| 8 | `10commandments:chunk-0021:unit-01` | `10commandments:chunk-0021` | 0.53339142 |
| 9 | `10commandments:chunk-0076:unit-01` | `10commandments:chunk-0076` | 0.52889681 |
| 10 | `10commandments:chunk-0080:unit-01` | `10commandments:chunk-0080` | 0.52819037 |
| 11 | `10commandments:chunk-0109:unit-01` | `10commandments:chunk-0109` | 0.52790827 |
| 12 | `10commandments:chunk-0111:unit-01` | `10commandments:chunk-0111` | 0.52713358 |

### Dense parents

| Rank | Parent | Score | Deciding unit | Unit rank |
| --- | --- | --- | --- | --- |
| 1 | `10commandments:chunk-0056` | 0.58578598 | `10commandments:chunk-0056:unit-02` | 1 |
| 2 | `10commandments:chunk-0057` | 0.57631755 | `10commandments:chunk-0057:unit-01` | 2 |
| 3 | `10commandments:chunk-0092` | 0.54948264 | `10commandments:chunk-0092:unit-02` | 3 |
| 4 | `10commandments:chunk-0082` | 0.54931581 | `10commandments:chunk-0082:unit-01` | 4 |
| 5 | `10commandments:chunk-0080` | 0.54371721 | `10commandments:chunk-0080:unit-02` | 6 |
| 6 | `10commandments:chunk-0021` | 0.53339142 | `10commandments:chunk-0021:unit-01` | 8 |
| 7 | `10commandments:chunk-0076` | 0.52889681 | `10commandments:chunk-0076:unit-01` | 9 |
| 8 | `10commandments:chunk-0109` | 0.52790827 | `10commandments:chunk-0109:unit-01` | 11 |
| 9 | `10commandments:chunk-0111` | 0.52713358 | `10commandments:chunk-0111:unit-01` | 12 |
| 10 | `10commandments:chunk-0100` | 0.52673942 | `10commandments:chunk-0100:unit-02` | 13 |
| 11 | `10commandments:chunk-0033` | 0.52623117 | `10commandments:chunk-0033:unit-01` | 14 |
| 12 | `10commandments:chunk-0066` | 0.52505726 | `10commandments:chunk-0066:unit-01` | 15 |

- Best unit: `10commandments:chunk-0076:unit-01` at rank 9, score 0.52889681
- Parent rank after first-unique collapse: 7
- Inside the five-parent passage list: no
- Inside the final three-passage prompt: no
- Prompt parents: `10commandments:chunk-0056`, `10commandments:chunk-0057`, `10commandments:chunk-0092`

### Lexical units

| Rank | Unit | Parent | Score |
| --- | --- | --- | --- |
| 1 | `10commandments:chunk-0076:unit-01` | `10commandments:chunk-0076` | 13.08018040 |
| 2 | `10commandments:chunk-0081:unit-01` | `10commandments:chunk-0081` | 12.47772782 |
| 3 | `10commandments:chunk-0100:unit-02` | `10commandments:chunk-0100` | 9.70135322 |
| 4 | `10commandments:chunk-0070:unit-01` | `10commandments:chunk-0070` | 8.98094296 |
| 5 | `10commandments:chunk-0085:unit-01` | `10commandments:chunk-0085` | 7.32330001 |
| 6 | `10commandments:chunk-0054:unit-02` | `10commandments:chunk-0054` | 7.19970609 |
| 7 | `halewotegziabher:chunk-0003:unit-01` | `halewotegziabher:chunk-0003` | 6.86725810 |
| 8 | `10commandments:chunk-0092:unit-02` | `10commandments:chunk-0092` | 6.63338447 |
| 9 | `10commandments:chunk-0080:unit-02` | `10commandments:chunk-0080` | 6.59678283 |
| 10 | `10commandments:chunk-0040:unit-01` | `10commandments:chunk-0040` | 6.31502914 |
| 11 | `10commandments:chunk-0006:unit-02` | `10commandments:chunk-0006` | 5.95480063 |
| 12 | `10commandments:chunk-0031:unit-01` | `10commandments:chunk-0031` | 5.78655589 |

### Lexical parents

| Rank | Parent | Score | Deciding unit | Unit rank |
| --- | --- | --- | --- | --- |
| 1 | `10commandments:chunk-0076` | 13.08018040 | `10commandments:chunk-0076:unit-01` | 1 |
| 2 | `10commandments:chunk-0081` | 12.47772782 | `10commandments:chunk-0081:unit-01` | 2 |
| 3 | `10commandments:chunk-0100` | 9.70135322 | `10commandments:chunk-0100:unit-02` | 3 |
| 4 | `10commandments:chunk-0070` | 8.98094296 | `10commandments:chunk-0070:unit-01` | 4 |
| 5 | `10commandments:chunk-0085` | 7.32330001 | `10commandments:chunk-0085:unit-01` | 5 |
| 6 | `10commandments:chunk-0054` | 7.19970609 | `10commandments:chunk-0054:unit-02` | 6 |
| 7 | `halewotegziabher:chunk-0003` | 6.86725810 | `halewotegziabher:chunk-0003:unit-01` | 7 |
| 8 | `10commandments:chunk-0092` | 6.63338447 | `10commandments:chunk-0092:unit-02` | 8 |
| 9 | `10commandments:chunk-0080` | 6.59678283 | `10commandments:chunk-0080:unit-02` | 9 |
| 10 | `10commandments:chunk-0040` | 6.31502914 | `10commandments:chunk-0040:unit-01` | 10 |
| 11 | `10commandments:chunk-0006` | 5.95480063 | `10commandments:chunk-0006:unit-02` | 11 |
| 12 | `10commandments:chunk-0031` | 5.78655589 | `10commandments:chunk-0031:unit-01` | 12 |

- Best unit: `10commandments:chunk-0076:unit-01` at rank 1, score 13.08018040
- Parent rank after first-unique collapse: 1
- Inside the five-parent passage list: yes
- Inside the final three-passage prompt: yes
- Prompt parents: `10commandments:chunk-0076`, `10commandments:chunk-0081`, `10commandments:chunk-0100`

### Hybrid units

| Rank | Unit | Parent | RRF | Dense rank | Lexical rank |
| --- | --- | --- | --- | --- | --- |
| 1 | `10commandments:chunk-0076:unit-01` | `10commandments:chunk-0076` | 0.03088620 | 9 | 1 |
| 2 | `10commandments:chunk-0092:unit-02` | `10commandments:chunk-0092` | 0.03057890 | 3 | 8 |
| 3 | `10commandments:chunk-0080:unit-02` | `10commandments:chunk-0080` | 0.02964427 | 6 | 9 |
| 4 | `10commandments:chunk-0100:unit-02` | `10commandments:chunk-0100` | 0.02957165 | 13 | 3 |
| 5 | `10commandments:chunk-0057:unit-01` | `10commandments:chunk-0057` | 0.02946237 | 2 | 15 |
| 6 | `10commandments:chunk-0082:unit-01` | `10commandments:chunk-0082` | 0.02913851 | 4 | 14 |
| 7 | `10commandments:chunk-0056:unit-01` | `10commandments:chunk-0056` | 0.02742537 | 7 | 20 |
| 8 | `10commandments:chunk-0081:unit-01` | `10commandments:chunk-0081` | 0.02665535 | 35 | 2 |
| 9 | `10commandments:chunk-0056:unit-02` | `10commandments:chunk-0056` | 0.02649445 | 1 | 39 |
| 10 | `10commandments:chunk-0092:unit-01` | `10commandments:chunk-0092` | 0.02613730 | 5 | 33 |
| 11 | `10commandments:chunk-0070:unit-01` | `10commandments:chunk-0070` | 0.02514881 | 45 | 4 |
| 12 | `halewotegziabher:chunk-0003:unit-01` | `halewotegziabher:chunk-0003` | 0.02409969 | 49 | 7 |

### Hybrid parents

| Rank | Parent | RRF | Dense rank | Lexical rank | Deciding unit |
| --- | --- | --- | --- | --- | --- |
| 1 | `10commandments:chunk-0076` | 0.03088620 | 9 | 1 | `10commandments:chunk-0076:unit-01` |
| 2 | `10commandments:chunk-0092` | 0.03057890 | 3 | 8 | `10commandments:chunk-0092:unit-02` |
| 3 | `10commandments:chunk-0080` | 0.02964427 | 6 | 9 | `10commandments:chunk-0080:unit-02` |
| 4 | `10commandments:chunk-0100` | 0.02957165 | 13 | 3 | `10commandments:chunk-0100:unit-02` |
| 5 | `10commandments:chunk-0057` | 0.02946237 | 2 | 15 | `10commandments:chunk-0057:unit-01` |
| 6 | `10commandments:chunk-0082` | 0.02913851 | 4 | 14 | `10commandments:chunk-0082:unit-01` |
| 7 | `10commandments:chunk-0056` | 0.02742537 | 7 | 20 | `10commandments:chunk-0056:unit-01` |
| 8 | `10commandments:chunk-0081` | 0.02665535 | 35 | 2 | `10commandments:chunk-0081:unit-01` |
| 9 | `10commandments:chunk-0070` | 0.02514881 | 45 | 4 | `10commandments:chunk-0070:unit-01` |
| 10 | `halewotegziabher:chunk-0003` | 0.02409969 | 49 | 7 | `halewotegziabher:chunk-0003:unit-01` |
| 11 | `10commandments:chunk-0085` | 0.02351470 | 63 | 5 | `10commandments:chunk-0085:unit-01` |
| 12 | `10commandments:chunk-0054` | 0.02255892 | 75 | 6 | `10commandments:chunk-0054:unit-02` |

- Best unit: `10commandments:chunk-0076:unit-01` at rank 1, score 0.03088620
- Parent rank after first-unique collapse: 1
- Inside the five-parent passage list: yes
- Inside the final three-passage prompt: yes
- Prompt parents: `10commandments:chunk-0076`, `10commandments:chunk-0092`, `10commandments:chunk-0080`

### Production dense top 20

| Rank | Unit | Parent | Score |
| --- | --- | --- | --- |
| 1 | `10commandments:chunk-0056:unit-02` | `10commandments:chunk-0056` | 0.58578598 |
| 2 | `10commandments:chunk-0057:unit-01` | `10commandments:chunk-0057` | 0.57631755 |
| 3 | `10commandments:chunk-0092:unit-02` | `10commandments:chunk-0092` | 0.54948264 |
| 4 | `10commandments:chunk-0082:unit-01` | `10commandments:chunk-0082` | 0.54931581 |
| 5 | `10commandments:chunk-0092:unit-01` | `10commandments:chunk-0092` | 0.54881644 |
| 6 | `10commandments:chunk-0080:unit-02` | `10commandments:chunk-0080` | 0.54371721 |
| 7 | `10commandments:chunk-0056:unit-01` | `10commandments:chunk-0056` | 0.53581309 |
| 8 | `10commandments:chunk-0021:unit-01` | `10commandments:chunk-0021` | 0.53339142 |
| 9 | `10commandments:chunk-0076:unit-01` | `10commandments:chunk-0076` | 0.52889681 |
| 10 | `10commandments:chunk-0080:unit-01` | `10commandments:chunk-0080` | 0.52819037 |
| 11 | `10commandments:chunk-0109:unit-01` | `10commandments:chunk-0109` | 0.52790827 |
| 12 | `10commandments:chunk-0111:unit-01` | `10commandments:chunk-0111` | 0.52713358 |
| 13 | `10commandments:chunk-0100:unit-02` | `10commandments:chunk-0100` | 0.52673942 |
| 14 | `10commandments:chunk-0033:unit-01` | `10commandments:chunk-0033` | 0.52623117 |
| 15 | `10commandments:chunk-0066:unit-01` | `10commandments:chunk-0066` | 0.52505726 |
| 16 | `10commandments:chunk-0109:unit-02` | `10commandments:chunk-0109` | 0.52161622 |
| 17 | `10commandments:chunk-0107:unit-01` | `10commandments:chunk-0107` | 0.52008450 |
| 18 | `10commandments:chunk-0108:unit-01` | `10commandments:chunk-0108` | 0.51915628 |
| 19 | `10commandments:chunk-0069:unit-01` | `10commandments:chunk-0069` | 0.51915026 |
| 20 | `10commandments:chunk-0018:unit-01` | `10commandments:chunk-0018` | 0.51876485 |

### Production dense parents

| Rank | Parent | Score | Deciding unit | Unit rank |
| --- | --- | --- | --- | --- |
| 1 | `10commandments:chunk-0056` | 0.58578598 | `10commandments:chunk-0056:unit-02` | 1 |
| 2 | `10commandments:chunk-0057` | 0.57631755 | `10commandments:chunk-0057:unit-01` | 2 |
| 3 | `10commandments:chunk-0092` | 0.54948264 | `10commandments:chunk-0092:unit-02` | 3 |
| 4 | `10commandments:chunk-0082` | 0.54931581 | `10commandments:chunk-0082:unit-01` | 4 |
| 5 | `10commandments:chunk-0080` | 0.54371721 | `10commandments:chunk-0080:unit-02` | 6 |

- Best unit: `10commandments:chunk-0076:unit-01` at rank 9, score 0.52889681
- Parent rank after first-unique collapse: none
- Inside the five-parent passage list: no
- Inside the final three-passage prompt: no
- Prompt parents: `10commandments:chunk-0056`, `10commandments:chunk-0057`, `10commandments:chunk-0092`

## URL-only page

`halewotegziabher:chunk-0005:unit-01` is the only prepared unit whose text is exactly `www.ethiopianorthodox.org`. It is `halewotegziabher` page 3, source quality 35.0. The page has no answer text, so the experiment can drop it from candidate lists.

The chunk remains in `halewotegziabher.chunks.json`, the retrieval-unit file, and the vector index. The filter is applied only while scoring this experiment.

- Best dense rank of that unit across this run: 168.
- Worst dense rank of that unit: 197.
- It occupies a dense top-10 parent slot: no.
- It occupies a hybrid top-10 parent slot: no.
- Filtered and unfiltered Recall@3/5/10 match for dense and hybrid: yes.
- Filtered theft parent ranks: dense 7, hybrid 1.
- Filtered theft passage in the final three: dense no, hybrid yes.

## Movement

- No metric-eligible cutoff improves.
- Loss at @3: `paraphrased-01` moves from rank 1 to 8.
- Loss at @5: `paraphrased-01` moves from rank 1 to 8.
- Loss at @3: `paraphrased-03` moves from rank 3 to 5.
- Labeled parent ranks that get worse: 5. Ranks that get better: 8.
- Worse parent `10commandments:chunk-0047` on `direct-04`: 2 to 4.
- Worse parent `10commandments:chunk-0009` on `paraphrased-01`: 1 to 18.
- Worse parent `10commandments:chunk-0010` on `paraphrased-01`: 2 to 8.
- Worse parent `10commandments:chunk-0058` on `paraphrased-03`: 3 to 5.
- Worse parent `10commandments:chunk-0102` on `paraphrased-05`: 1 to 3.

## Follow-up

Hybrid retrieval loses at least one official cutoff. That rejects a production change. The traced question does not outweigh an official regression.

## Limitations

- Reciprocal Rank Fusion uses k=60. That constant was not tuned on this question set or on the traced question.
- BM25 compares surface tokens. Amharic morphology and OCR spelling differences do not match unless the written form is the same.
- Dense similarity and BM25 are different scales. The experiment fuses ranks and does not calibrate the two scores onto one scale.
- The dense order is Chroma HNSW over cosine distance. Asking for every unit can still differ from a top-20 query.
- The traced question's supporting parent comes from manual-review-questions-20.json. That file is still awaiting human review and is not part of ground-truth-v3.
- Recall@10 is measured on the full parent order. Live answers still receive only the first five parents from a 20-unit search, then at most three passages.
- Parent score is the score of the first unit of that parent, not a sum across sibling units.
- The URL-only page stays in the source corpus and in the vector index. Dropping it here does not change those files.
- No answer text was generated, so this run does not show whether a higher rank would change an answer.
- One traced question is not evidence for changing the production retriever.
