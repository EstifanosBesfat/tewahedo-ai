"""Compare dense BGE-M3 with rank-fused lexical retrieval. No model calls.

The script reads the current index and writes a new evaluation file. It does
not upsert vectors, edit the corpus, or call Gemini or Groq.
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from app.answers.groq import (  # noqa: E402
    PROMPT_PASSAGE_LIMIT as GENERATOR_PROMPT_LIMIT,
)
from app.answers.groq import select_prompt_passages  # noqa: E402
from app.answers.passages import ParentCorpus, passages_from_search_results  # noqa: E402
from app.answers.schemas import AnswerGenerationRequest  # noqa: E402
from app.preparation.retrieval_units import parent_chunk_id  # noqa: E402
from app.retrieval.hybrid_experiment import (  # noqa: E402
    BM25_B,
    BM25_K1,
    PROMPT_PARENT_WIDTH,
    PROMPT_PASSAGE_LIMIT,
    RECALL_CUTOFFS,
    RRF_K,
    Bm25Index,
    cutoff_changes,
    exclude_units,
    is_url_only_passage,
    parent_ids_in_rank_order,
    question_parent_judgment,
    recall_totals,
    reciprocal_rank_fusion,
    require_same_members,
    supporting_rank_changes,
    url_only_ids,
)
from app.retrieval.runtime import (  # noqa: E402
    DEFAULT_BGE_M3_VECTOR_STORE_PATH,
    create_bge_m3_service,
)
from app.retrieval.schemas import SearchResult  # noqa: E402
from app.retrieval.store import BGE_M3_COLLECTION_NAME  # noqa: E402

EVAL_DIR = BACKEND_ROOT / "data" / "evaluation"
PROCESSED = BACKEND_ROOT / "data" / "processed"
OUTPUT_JSON = EVAL_DIR / "hybrid-rrf-experiment-2026-10-24.json"
OUTPUT_REPORT = EVAL_DIR / "hybrid-rrf-experiment-2026-10-24-report.md"
GROUND_TRUTH_PATH = EVAL_DIR / "ground-truth-v3.json"
QUESTION_PATH = EVAL_DIR / "amharic_retrieval_questions.json"
REVIEW_PATH = EVAL_DIR / "manual-review-questions-20.json"
DIAGNOSTIC_PATH = EVAL_DIR / "paraphrased-02-retrieval-diagnostic.json"
CORPUS_PATHS = [
    PROCESSED / "10commandments.chunks.json",
    PROCESSED / "meron.chunks.json",
    PROCESSED / "halewotegziabher.chunks.json",
]
UNIT_PATHS = [
    PROCESSED / "10commandments.retrieval-units.json",
    PROCESSED / "meron.retrieval-units.json",
    PROCESSED / "halewotegziabher.retrieval-units.json",
]
PRODUCTION_TOP_K = 20
PARENT_HEAD = 10
TRACE_UNIT_HEAD = 12
TRACE_PARENT_HEAD = 12
PROTECTED_OUTPUT_NAMES = {
    "ground-truth-v3.json",
    "amharic_retrieval_questions.json",
    "retrieval-evaluation-bge-m3.json",
    "retrieval-evaluation-bge-m3-report.md",
    "retrieval-evaluation-v3.json",
    "paraphrased-02-retrieval-diagnostic.json",
    "manual-review-questions-20.json",
}


def write_text(path: Path, text: str) -> None:
    if path.name in PROTECTED_OUTPUT_NAMES:
        raise ValueError(f"refusing to write protected file {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def load_catalog() -> tuple[dict[str, dict[str, object]], list[str]]:
    catalog: dict[str, dict[str, object]] = {}
    order: list[str] = []
    for path in UNIT_PATHS:
        document = json.loads(path.read_text(encoding="utf-8"))
        for unit in document["units"]:
            unit_id = str(unit["chunk_id"])
            parent_id = parent_chunk_id(unit_id)
            if str(unit["parent_chunk_id"]) != parent_id:
                raise ValueError(f"{unit_id} parent field does not match its id")
            if unit_id in catalog:
                raise ValueError(f"duplicate unit {unit_id}")
            catalog[unit_id] = {
                "unit_id": unit_id,
                "parent_chunk_id": parent_id,
                "text": str(unit["text"]),
                "page_start": int(unit["page_start"]),
                "page_end": int(unit["page_end"]),
                "document_id": str(unit["document_id"]),
                "extraction_method": str(unit["extraction_method"]),
                "source_quality_score": float(unit["source_quality_score"]),
            }
            order.append(unit_id)
    return catalog, order


def load_official_questions() -> tuple[list[dict[str, object]], dict[str, object]]:
    ground_truth = json.loads(GROUND_TRUTH_PATH.read_text(encoding="utf-8"))
    question_set = json.loads(QUESTION_PATH.read_text(encoding="utf-8"))
    ground_questions = ground_truth["questions"]
    asked = question_set["questions"]
    if [item["question_id"] for item in ground_questions] != [
        item["question_id"] for item in asked
    ]:
        raise ValueError("ground truth ids do not match the retrieval question set")
    questions: list[dict[str, object]] = []
    for ground_row, asked_row in zip(ground_questions, asked, strict=True):
        if ground_row["question"] != asked_row["question"]:
            raise ValueError(f"{ground_row['question_id']} text does not match")
        relevant = [str(chunk_id) for chunk_id in ground_row["relevant_chunk_ids"]]
        questions.append(
            {
                "question_id": str(ground_row["question_id"]),
                "question": str(ground_row["question"]),
                "category": str(ground_row["question_type"]),
                "metric_eligible": bool(ground_row["metric_eligible"]),
                "relevant_parent_ids": relevant,
            }
        )
    eligible = sum(1 for question in questions if question["metric_eligible"])
    if eligible != int(ground_truth["metric_eligible_count"]):
        raise ValueError("metric-eligible count does not match the question rows")
    return questions, ground_truth


def load_trace_questions() -> list[dict[str, object]]:
    """Use the diagnostic's prompt misses and the review file's stored labels."""

    diagnostic = json.loads(DIAGNOSTIC_PATH.read_text(encoding="utf-8"))
    review = json.loads(REVIEW_PATH.read_text(encoding="utf-8"))
    review_by_id = {str(item["question_id"]): item for item in review["questions"]}
    traces: list[dict[str, object]] = []
    for row in diagnostic["questions"]:
        if row.get("in_prompt") is True:
            continue
        question_id = str(row["question_id"])
        stored = review_by_id[question_id]
        if " ".join(str(stored["question"]).split()) != " ".join(str(row["question"]).split()):
            raise ValueError(f"{question_id} does not match the diagnostic wording")
        labels = [str(chunk_id) for chunk_id in stored["chunk_ids"]]
        target = str(row["target_parent_chunk_id"])
        if not labels or target not in labels:
            raise ValueError(f"{question_id} has no stored label for the diagnostic target")
        traces.append(
            {
                "question_id": question_id,
                "question": str(stored["question"]),
                "category": str(stored["category"]),
                "metric_eligible": False,
                "relevant_parent_ids": labels,
                "label_source": "backend/data/evaluation/manual-review-questions-20.json",
                "label_status": str(review["status"]),
                "diagnostic_target_parent_id": target,
            }
        )
    if not traces:
        raise ValueError("the diagnostic did not record a prompt miss")
    return traces


def find_local_model() -> Path:
    candidates: list[Path] = []
    snapshot_root = (
        Path.home()
        / ".cache"
        / "huggingface"
        / "hub"
        / "models--BAAI--bge-m3"
        / "snapshots"
    )
    if snapshot_root.is_dir():
        candidates.extend(path for path in snapshot_root.iterdir() if path.is_dir())
    candidates.append(Path.home() / ".cache" / "huggingface" / "tewahedo-bge-m3")
    for path in candidates:
        if (path / "config.json").is_file():
            return path
    raise FileNotFoundError("local BGE-M3 files were not found")


def annotate_dense(
    hits: Sequence[SearchResult],
    catalog: Mapping[str, Mapping[str, object]],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for rank, hit in enumerate(hits, start=1):
        unit = catalog[hit.chunk_id]
        parent_id = str(unit["parent_chunk_id"])
        if parent_chunk_id(hit.chunk_id) != parent_id:
            raise ValueError(f"{hit.chunk_id} is not the catalog parent")
        if hit.page_start != unit["page_start"] or hit.page_end != unit["page_end"]:
            raise ValueError(f"{hit.chunk_id} page metadata does not match the unit file")
        if hit.text != unit["text"]:
            raise ValueError(f"{hit.chunk_id} index text does not match the unit file")
        rows.append(
            {
                "unit_id": hit.chunk_id,
                "parent_chunk_id": parent_id,
                "rank": rank,
                "score": hit.similarity_score,
                "dense_similarity": hit.similarity_score,
                "dense_rank": rank,
                "page_start": int(unit["page_start"]),
                "page_end": int(unit["page_end"]),
            }
        )
    return rows


def annotate_lexical(
    raw_rows: Sequence[Mapping[str, object]],
    catalog: Mapping[str, Mapping[str, object]],
    dense_by_id: Mapping[str, Mapping[str, object]],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for raw in raw_rows:
        unit_id = str(raw["unit_id"])
        unit = catalog[unit_id]
        dense = dense_by_id[unit_id]
        rows.append(
            {
                "unit_id": unit_id,
                "parent_chunk_id": str(unit["parent_chunk_id"]),
                "rank": int(raw["rank"]),
                "score": float(raw["score"]),
                "lexical_rank": int(raw["rank"]),
                "lexical_score": float(raw["score"]),
                "dense_similarity": dense["dense_similarity"],
                "dense_rank": dense["dense_rank"],
                "page_start": int(unit["page_start"]),
                "page_end": int(unit["page_end"]),
            }
        )
    return rows


def fuse_rows(
    dense_rows: Sequence[Mapping[str, object]],
    lexical_rows: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    dense_ids = [str(row["unit_id"]) for row in dense_rows]
    lexical_ids = [str(row["unit_id"]) for row in lexical_rows]
    require_same_members([dense_ids, lexical_ids])
    fused = reciprocal_rank_fusion([dense_ids, lexical_ids], k=RRF_K)
    dense_by_id = {str(row["unit_id"]): row for row in dense_rows}
    lexical_by_id = {str(row["unit_id"]): row for row in lexical_rows}
    rows: list[dict[str, object]] = []
    for item in fused:
        dense = dense_by_id[item.unit_id]
        lexical = lexical_by_id[item.unit_id]
        rows.append(
            {
                "unit_id": item.unit_id,
                "parent_chunk_id": str(dense["parent_chunk_id"]),
                "rank": item.rank,
                "score": item.rrf_score,
                "dense_similarity": dense["dense_similarity"],
                "dense_rank": item.component_ranks[0],
                "lexical_rank": item.component_ranks[1],
                "lexical_score": lexical["score"],
                "page_start": dense["page_start"],
                "page_end": dense["page_end"],
            }
        )
    return rows


def filter_dense_rows(
    dense_rows: Sequence[Mapping[str, object]],
    excluded_ids: set[str],
) -> list[dict[str, object]]:
    rows = exclude_units(dense_rows, excluded_ids)
    for row in rows:
        row["dense_rank"] = row["rank"]
    return rows


def parent_ranking(unit_rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    parent_ids = parent_ids_in_rank_order(str(row["unit_id"]) for row in unit_rows)
    first: dict[str, Mapping[str, object]] = {}
    for row in unit_rows:
        first.setdefault(str(row["parent_chunk_id"]), row)
    ranked: list[dict[str, object]] = []
    for rank, parent_id in enumerate(parent_ids, start=1):
        unit = first[parent_id]
        record = {
            "rank": rank,
            "parent_chunk_id": parent_id,
            "score": unit["score"],
            "deciding_unit_id": unit["unit_id"],
            "deciding_unit_rank": unit["rank"],
            "dense_similarity": unit["dense_similarity"],
        }
        for key in ("dense_rank", "lexical_rank", "lexical_score"):
            if key in unit:
                record[key] = unit[key]
        ranked.append(record)
    return ranked


def judge(
    question: Mapping[str, object],
    parents: Sequence[Mapping[str, object]],
    cutoffs: Sequence[int] = RECALL_CUTOFFS,
) -> dict[str, object]:
    return question_parent_judgment(
        question_id=str(question["question_id"]),
        metric_eligible=bool(question["metric_eligible"]),
        relevant_parent_ids=[str(chunk_id) for chunk_id in question["relevant_parent_ids"]],
        parent_ids=[str(row["parent_chunk_id"]) for row in parents],
        cutoffs=cutoffs,
    )


def search_results_in_order(
    unit_rows: Sequence[Mapping[str, object]],
    catalog: Mapping[str, Mapping[str, object]],
) -> list[SearchResult]:
    results: list[SearchResult] = []
    for row in unit_rows:
        unit = catalog[str(row["unit_id"])]
        results.append(
            SearchResult(
                similarity_score=float(row["dense_similarity"]),
                document_id=str(unit["document_id"]),
                chunk_id=str(row["unit_id"]),
                page_start=int(row["page_start"]),
                page_end=int(row["page_end"]),
                text=str(unit["text"]),
                extraction_method=str(unit["extraction_method"]),
                source_quality_score=float(unit["source_quality_score"]),
            )
        )
    return results


def prompt_from_rows(
    question: Mapping[str, object],
    unit_rows: Sequence[Mapping[str, object]],
    catalog: Mapping[str, Mapping[str, object]],
    corpus: ParentCorpus,
) -> dict[str, object]:
    passages = passages_from_search_results(
        search_results_in_order(unit_rows, catalog),
        corpus,
        width=PROMPT_PARENT_WIDTH,
    )
    request = AnswerGenerationRequest(
        question_id=str(question["question_id"]),
        question=str(question["question"]),
        language="am",
        passages=passages,
    )
    selected, estimate = select_prompt_passages(request)
    passage_ids = [passage.parent_chunk_id for passage in passages]
    selected_ids = [passage.parent_chunk_id for passage in selected]
    return {
        "passage_parent_ids": passage_ids,
        "prompt_parent_ids": selected_ids,
        "prompt_token_estimate": estimate,
        "dropped_for_tokens": [
            parent_id
            for parent_id in passage_ids[:GENERATOR_PROMPT_LIMIT]
            if parent_id not in selected_ids
        ],
    }


def prompt_from_hits(
    question: Mapping[str, object],
    hits: Sequence[SearchResult],
    corpus: ParentCorpus,
) -> dict[str, object]:
    passages = passages_from_search_results(hits, corpus)
    request = AnswerGenerationRequest(
        question_id=str(question["question_id"]),
        question=str(question["question"]),
        language="am",
        passages=passages,
    )
    selected, estimate = select_prompt_passages(request)
    passage_ids = [passage.parent_chunk_id for passage in passages]
    selected_ids = [passage.parent_chunk_id for passage in selected]
    return {
        "passage_parent_ids": passage_ids,
        "prompt_parent_ids": selected_ids,
        "prompt_token_estimate": estimate,
        "dropped_for_tokens": [
            parent_id
            for parent_id in passage_ids[:GENERATOR_PROMPT_LIMIT]
            if parent_id not in selected_ids
        ],
    }


def trace_parent(
    unit_rows: Sequence[Mapping[str, object]],
    parents: Sequence[Mapping[str, object]],
    prompt: Mapping[str, object],
    target_parent: str,
) -> dict[str, object]:
    matches = [row for row in unit_rows if row["parent_chunk_id"] == target_parent]
    best = min(matches, key=lambda row: int(row["rank"])) if matches else None
    parent = next(
        (row for row in parents if row["parent_chunk_id"] == target_parent),
        None,
    )
    prompt_ids = [str(parent_id) for parent_id in prompt["prompt_parent_ids"]]
    return {
        "target_parent_chunk_id": target_parent,
        "unit_id": None if best is None else best["unit_id"],
        "unit_rank": None if best is None else best["rank"],
        "unit_score": None if best is None else best["score"],
        "parent_rank": None if parent is None else parent["rank"],
        "parent_score": None if parent is None else parent["score"],
        "in_passage_list": bool(parent is not None and int(parent["rank"]) <= PROMPT_PARENT_WIDTH),
        "in_final_prompt": target_parent in prompt_ids,
        "prompt_parent_ids": prompt_ids,
    }


def method_view(
    question: Mapping[str, object],
    unit_rows: Sequence[Mapping[str, object]],
    *,
    catalog: Mapping[str, Mapping[str, object]] | None = None,
    corpus: ParentCorpus | None = None,
    with_prompt: bool = False,
    parent_limit: int | None = PARENT_HEAD,
    unit_limit: int | None = None,
    target_parent: str | None = None,
) -> dict[str, object]:
    parents = parent_ranking(unit_rows)
    judgment = judge(question, parents)
    view: dict[str, object] = {
        "judgment": judgment,
        "parent_count": len(parents),
        "parents": parents if parent_limit is None else parents[:parent_limit],
    }
    if unit_limit is not None:
        view["units"] = visible_rows(unit_rows, target_parent, unit_limit)
    if with_prompt:
        if catalog is None or corpus is None:
            raise ValueError("prompt selection needs the corpus")
        prompt = prompt_from_rows(question, unit_rows, catalog, corpus)
        view["prompt"] = prompt
        if target_parent is not None:
            view["target"] = trace_parent(unit_rows, parents, prompt, target_parent)
    return view


def visible_rows(
    rows: Sequence[Mapping[str, object]],
    target_parent: str | None,
    limit: int,
) -> list[dict[str, object]]:
    shown = [dict(row) for row in rows[:limit]]
    if target_parent is None:
        return shown
    if any(row.get("parent_chunk_id") == target_parent for row in shown):
        return shown
    for row in rows:
        if row.get("parent_chunk_id") == target_parent:
            shown.append(dict(row))
            break
    return shown


def public_question(
    question: Mapping[str, object],
    dense_rows: Sequence[Mapping[str, object]],
    lexical_rows: Sequence[Mapping[str, object]],
    hybrid_rows: Sequence[Mapping[str, object]],
    production_rows: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    dense_parents = parent_ranking(dense_rows)
    lexical_parents = parent_ranking(lexical_rows)
    hybrid_parents = parent_ranking(hybrid_rows)
    production_ids = parent_ids_in_rank_order(
        [str(row["unit_id"]) for row in production_rows],
        width=PROMPT_PARENT_WIDTH,
    )
    production_judgment = question_parent_judgment(
        question_id=str(question["question_id"]),
        metric_eligible=bool(question["metric_eligible"]),
        relevant_parent_ids=[str(chunk_id) for chunk_id in question["relevant_parent_ids"]],
        parent_ids=production_ids,
        cutoffs=(3, 5),
    )
    broad_ids = [str(row["parent_chunk_id"]) for row in dense_parents]
    return {
        "question_id": question["question_id"],
        "category": question["category"],
        "metric_eligible": question["metric_eligible"],
        "relevant_parent_ids": list(question["relevant_parent_ids"]),
        "dense": {
            "judgment": judge(question, dense_parents),
            "top_parents": dense_parents[:PARENT_HEAD],
        },
        "lexical": {
            "judgment": judge(question, lexical_parents),
            "top_parents": lexical_parents[:PARENT_HEAD],
        },
        "hybrid": {
            "judgment": judge(question, hybrid_parents),
            "top_parents": hybrid_parents[:PARENT_HEAD],
        },
        "production_dense": {
            "judgment": production_judgment,
            "parent_ids": production_ids,
        },
        "broad_top5_matches_production": broad_ids[:PROMPT_PARENT_WIDTH] == production_ids,
        "top20_matches_full_prefix": [str(row["unit_id"]) for row in dense_rows[:PRODUCTION_TOP_K]]
        == [str(row["unit_id"]) for row in production_rows],
    }


def ranks_of(question_row: Mapping[str, object], method: str) -> list[dict[str, object]]:
    judgment = question_row[method]["judgment"]
    if not isinstance(judgment, Mapping):
        raise TypeError("judgment must be an object")
    labels = judgment["supporting_parents"]
    if not isinstance(labels, list):
        raise TypeError("supporting parents must be a list")
    return [dict(label) for label in labels if isinstance(label, Mapping)]


def rank_is_worse(before: object, after: object) -> bool:
    if before is None:
        return False
    if after is None:
        return True
    return int(after) > int(before)


def follow_up_text(
    changes: Mapping[str, list[dict[str, object]]],
    rank_changes: Sequence[Mapping[str, object]],
) -> str:
    worse = [
        row
        for row in rank_changes
        if row["metric_eligible"] and rank_is_worse(row["dense_rank"], row["hybrid_rank"])
    ]
    if changes["regressed"]:
        return (
            "Hybrid retrieval loses at least one official cutoff. "
            "That rejects a production change. The traced question does not outweigh an official regression."
        )
    if changes["improved"] and worse:
        return (
            "Some official cutoffs improve while at least one labeled parent rank gets worse. "
            "That mixed official-set result does not justify replacing production retrieval. "
            "A follow-up would need to inspect those rank losses before any implementation."
        )
    if changes["improved"]:
        return (
            "Official recall improves and no labeled parent rank gets worse. "
            "A separate implementation task can be scoped from that official-set result. "
            "The traced question is not the reason to adopt hybrid retrieval."
        )
    if worse:
        return (
            "Official Recall@3, Recall@5, and Recall@10 do not improve, and at least one "
            "labeled parent rank gets worse. This evidence does not justify a production change."
        )
    return (
        "Official Recall@3, Recall@5, and Recall@10 are unchanged, and no labeled parent "
        "rank gets worse. A change on the traced question would not, by itself, justify "
        "adopting hybrid retrieval or opening an implementation task."
    )


def percent(hits: int, eligible: int) -> str:
    if eligible == 0:
        return "0/0"
    return f"{hits}/{eligible} ({hits / eligible:.1%})"


def format_rank(value: object) -> str:
    return "none" if value is None else str(value)


def format_score(value: object) -> str:
    return f"{float(value):.8f}"


def yes_no(value: bool) -> str:
    return "yes" if value else "no"


def hit_word(value: object) -> str:
    return "hit" if value is True else "miss"


def recall_line(summary: Mapping[str, object], cutoff: int) -> str:
    hits = summary["hits"]
    if not isinstance(hits, Mapping):
        raise TypeError("hits must be an object")
    return percent(int(hits[str(cutoff)]), int(summary["eligible"]))


def markdown_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return lines


def parent_markdown(
    parents: Sequence[Mapping[str, object]],
    target_parent: str,
    *,
    hybrid: bool,
) -> list[str]:
    shown = visible_rows(parents, target_parent, TRACE_PARENT_HEAD)
    if hybrid:
        headers = [
            "Rank",
            "Parent",
            "RRF",
            "Dense rank",
            "Lexical rank",
            "Deciding unit",
        ]
        body = [
            [
                str(row["rank"]),
                f"`{row['parent_chunk_id']}`",
                format_score(row["score"]),
                format_rank(row.get("dense_rank")),
                format_rank(row.get("lexical_rank")),
                f"`{row['deciding_unit_id']}`",
            ]
            for row in shown
        ]
    else:
        headers = ["Rank", "Parent", "Score", "Deciding unit", "Unit rank"]
        body = [
            [
                str(row["rank"]),
                f"`{row['parent_chunk_id']}`",
                format_score(row["score"]),
                f"`{row['deciding_unit_id']}`",
                str(row["deciding_unit_rank"]),
            ]
            for row in shown
        ]
    return markdown_table(headers, body)


def unit_markdown(
    units: Sequence[Mapping[str, object]],
    *,
    hybrid: bool,
) -> list[str]:
    if hybrid:
        headers = ["Rank", "Unit", "Parent", "RRF", "Dense rank", "Lexical rank"]
        body = [
            [
                str(row["rank"]),
                f"`{row['unit_id']}`",
                f"`{row['parent_chunk_id']}`",
                format_score(row["score"]),
                format_rank(row.get("dense_rank")),
                format_rank(row.get("lexical_rank")),
            ]
            for row in units
        ]
    else:
        headers = ["Rank", "Unit", "Parent", "Score"]
        body = [
            [
                str(row["rank"]),
                f"`{row['unit_id']}`",
                f"`{row['parent_chunk_id']}`",
                format_score(row["score"]),
            ]
            for row in units
        ]
    return markdown_table(headers, body)


def stage_lines(target: Mapping[str, object]) -> list[str]:
    return [
        f"- Best unit: `{target['unit_id']}` at rank {format_rank(target['unit_rank'])}, score {format_score(target['unit_score'])}",
        f"- Parent rank after first-unique collapse: {format_rank(target['parent_rank'])}",
        f"- Inside the five-parent passage list: {yes_no(bool(target['in_passage_list']))}",
        f"- Inside the final three-passage prompt: {yes_no(bool(target['in_final_prompt']))}",
        "- Prompt parents: "
        + ", ".join(f"`{parent_id}`" for parent_id in target["prompt_parent_ids"]),
    ]


def render_report(payload: Mapping[str, object]) -> str:
    dense_recall = payload["broad_dense_recall"]
    hybrid_recall = payload["broad_hybrid_recall"]
    lexical_recall = payload["broad_lexical_recall"]
    production_recall = payload["production_dense_recall"]
    theft = payload["theft_question"]
    if not isinstance(theft, Mapping):
        raise TypeError("theft question must be an object")
    dense_target = theft["dense"]["target"]
    hybrid_target = theft["hybrid"]["target"]
    lexical_target = theft["lexical"]["target"]
    production_target = theft["production_dense"]["target"]
    changes = payload["cutoff_changes"]
    if not isinstance(changes, Mapping):
        raise TypeError("cutoff changes must be an object")
    lines = [
        "# Dense and hybrid retrieval experiment",
        "",
        "Offline comparison on the current 197-unit BGE-M3 index. Production search, the prompt, the embedding model, and the index were not modified. No Gemini or Groq request was sent.",
        "",
        "## Protocol",
        "",
        "- Question set: `amharic_retrieval_questions.json`.",
        "- Supporting parents: `ground-truth-v3.json`. `direct-01` stays out of the denominator.",
        "- Dense scores are the current index cosine similarities, `1 - distance`.",
        f"- Lexical scores are Lucene BM25 with k1={BM25_K1} and b={BM25_B}. Tokens are surface forms. There is no stemmer.",
        f"- Hybrid order is Reciprocal Rank Fusion, `1 / ({RRF_K} + rank)`, summed across the dense list and the BM25 list. Raw scores are not added. k={RRF_K} is the published default and was not tuned.",
        "- Both lists contain every indexed unit, so a relevant parent is not dropped before fusion.",
        "- Parent order is the existing first-unique-parent collapse.",
        "- Recall@K is a hit when any labeled supporting parent is inside the first K parents.",
        f"- The final prompt is `select_prompt_passages` on the first {PROMPT_PARENT_WIDTH} parents. That selector keeps at most {GENERATOR_PROMPT_LIMIT} whole passages.",
        "- The live answer path still searches 20 units and collapses those to 5 parents. Its Recall@3 and Recall@5 are reported separately. Recall@10 is not defined on a five-parent list.",
        "",
        "## Comparison",
        "",
    ]
    lines.extend(
        markdown_table(
            [
                "Method",
                "Recall@3",
                "Recall@5",
                "Recall@10",
                "Theft parent rank",
                "Theft passage in final three",
            ],
            [
                [
                    "Dense-only BGE-M3",
                    recall_line(dense_recall, 3),
                    recall_line(dense_recall, 5),
                    recall_line(dense_recall, 10),
                    format_rank(dense_target["parent_rank"]),
                    yes_no(bool(dense_target["in_final_prompt"])),
                ],
                [
                    "Hybrid RRF",
                    recall_line(hybrid_recall, 3),
                    recall_line(hybrid_recall, 5),
                    recall_line(hybrid_recall, 10),
                    format_rank(hybrid_target["parent_rank"]),
                    yes_no(bool(hybrid_target["in_final_prompt"])),
                ],
            ],
        )
    )
    lines.extend(
        [
            "",
            f"Lexical BM25 alone, on the same parent protocol: Recall@3 {recall_line(lexical_recall, 3)}, Recall@5 {recall_line(lexical_recall, 5)}, Recall@10 {recall_line(lexical_recall, 10)}. It is not a candidate for the production path; it shows what the fusion is combining.",
            "",
            f"Current dense answer pool (top {PRODUCTION_TOP_K} units, five parents): Recall@3 {recall_line(production_recall, 3)}, Recall@5 {recall_line(production_recall, 5)}.",
            f"Questions whose first five broad dense parents match that production list: {payload['broad_top5_match_count']}/15.",
            f"Questions whose top-20 query matches the first 20 of the full query: {payload['top20_prefix_match_count']}/15.",
            "",
            "## Official questions",
            "",
        ]
    )
    question_rows = []
    support_rows = []
    questions = payload["questions"]
    if not isinstance(questions, list):
        raise TypeError("questions must be a list")
    for question in questions:
        dense_judgment = question["dense"]["judgment"]
        hybrid_judgment = question["hybrid"]["judgment"]
        question_rows.append(
            [
                str(question["question_id"]),
                "yes" if question["metric_eligible"] else "no",
                format_rank(dense_judgment["first_relevant_parent_rank"]),
                format_rank(hybrid_judgment["first_relevant_parent_rank"]),
                hit_word(dense_judgment["hits"]["3"]),
                hit_word(hybrid_judgment["hits"]["3"]),
                hit_word(dense_judgment["hits"]["5"]),
                hit_word(hybrid_judgment["hits"]["5"]),
                hit_word(dense_judgment["hits"]["10"]),
                hit_word(hybrid_judgment["hits"]["10"]),
            ]
        )
        for dense_label, hybrid_label in zip(
            dense_judgment["supporting_parents"],
            hybrid_judgment["supporting_parents"],
            strict=True,
        ):
            support_rows.append(
                [
                    str(question["question_id"]),
                    f"`{dense_label['parent_chunk_id']}`",
                    format_rank(dense_label["rank"]),
                    format_rank(hybrid_label["rank"]),
                ]
            )
    lines.extend(
        markdown_table(
            [
                "Question",
                "Eligible",
                "Dense rank",
                "Hybrid rank",
                "Dense@3",
                "Hybrid@3",
                "Dense@5",
                "Hybrid@5",
                "Dense@10",
                "Hybrid@10",
            ],
            question_rows,
        )
    )
    lines.extend(["", "### Supporting parent ranks", ""])
    if support_rows:
        lines.extend(
            markdown_table(
                ["Question", "Supporting parent", "Dense rank", "Hybrid rank"],
                support_rows,
            )
        )
    else:
        lines.append("No labeled supporting parents were stored.")
    lines.extend(
        [
            "",
            "## Theft question",
            "",
            f"- Question id: `{theft['question_id']}`.",
            f"- Label source: `{theft['label_source']}` ({theft['label_status']}). This question is not in the 14-question denominator.",
            f"- Supporting parent: `{theft['diagnostic_target_parent_id']}`.",
            "",
            "The dense, lexical, and hybrid ranks use the full unit pool. The production column is the live top-20 search after it is cut to five parents. Parent tables show the first 12 parents and the supporting parent when it ranks lower. The JSON file stores every collapsed parent for this question.",
            "",
            "### Where the supporting parent goes",
            "",
        ]
    )
    lines.extend(
        markdown_table(
            ["Stage", "Dense", "Lexical", "Hybrid", "Production passage list"],
            [
                [
                    "Unit rank",
                    format_rank(dense_target["unit_rank"]),
                    format_rank(lexical_target["unit_rank"]),
                    format_rank(hybrid_target["unit_rank"]),
                    format_rank(production_target["unit_rank"]),
                ],
                [
                    "Parent rank",
                    format_rank(dense_target["parent_rank"]),
                    format_rank(lexical_target["parent_rank"]),
                    format_rank(hybrid_target["parent_rank"]),
                    format_rank(production_target["parent_rank"]),
                ],
                [
                    "In five-parent list",
                    yes_no(bool(dense_target["in_passage_list"])),
                    yes_no(bool(lexical_target["in_passage_list"])),
                    yes_no(bool(hybrid_target["in_passage_list"])),
                    yes_no(bool(production_target["in_passage_list"])),
                ],
                [
                    "In final three",
                    yes_no(bool(dense_target["in_final_prompt"])),
                    yes_no(bool(lexical_target["in_final_prompt"])),
                    yes_no(bool(hybrid_target["in_final_prompt"])),
                    yes_no(bool(production_target["in_final_prompt"])),
                ],
            ],
        )
    )
    for title, key in (
        ("Dense units", "dense"),
        ("Lexical units", "lexical"),
        ("Hybrid units", "hybrid"),
    ):
        lines.extend(["", f"### {title}", ""])
        lines.extend(unit_markdown(theft[key]["units"], hybrid=key == "hybrid"))
        lines.extend(["", f"### {title.replace('units', 'parents')}", ""])
        lines.extend(
            parent_markdown(
                theft[key]["parents"],
                str(theft["diagnostic_target_parent_id"]),
                hybrid=key == "hybrid",
            )
        )
        lines.extend([""])
        lines.extend(stage_lines(theft[key]["target"]))
    lines.extend(["", "### Production dense top 20", ""])
    lines.extend(unit_markdown(theft["production_dense"]["units"], hybrid=False))
    lines.extend(["", "### Production dense parents", ""])
    lines.extend(
        parent_markdown(
            theft["production_dense"]["parents"],
            str(theft["diagnostic_target_parent_id"]),
            hybrid=False,
        )
    )
    lines.extend([""])
    lines.extend(stage_lines(production_target))
    url_filter = payload["url_only_filter"]
    if not isinstance(url_filter, Mapping):
        raise TypeError("url filter must be an object")
    lines.extend(
        [
            "",
            "## URL-only page",
            "",
            f"`{url_filter['unit_id']}` is the only prepared unit whose text is exactly `{url_filter['text']}`. It is `halewotegziabher` page {url_filter['page_start']}, source quality {url_filter['source_quality_score']}. The page has no answer text, so the experiment can drop it from candidate lists.",
            "",
            "The chunk remains in `halewotegziabher.chunks.json`, the retrieval-unit file, and the vector index. The filter is applied only while scoring this experiment.",
            "",
            f"- Best dense rank of that unit across this run: {url_filter['best_dense_rank']}.",
            f"- Worst dense rank of that unit: {url_filter['worst_dense_rank']}.",
            f"- It occupies a dense top-10 parent slot: {yes_no(bool(url_filter['in_dense_top10']))}.",
            f"- It occupies a hybrid top-10 parent slot: {yes_no(bool(url_filter['in_hybrid_top10']))}.",
            f"- Filtered and unfiltered Recall@3/5/10 match for dense and hybrid: {yes_no(bool(url_filter['recall_matches_unfiltered']))}.",
            f"- Filtered theft parent ranks: dense {format_rank(url_filter['theft_dense_parent_rank'])}, hybrid {format_rank(url_filter['theft_hybrid_parent_rank'])}.",
            f"- Filtered theft passage in the final three: dense {yes_no(bool(url_filter['theft_dense_in_prompt']))}, hybrid {yes_no(bool(url_filter['theft_hybrid_in_prompt']))}.",
            "",
            "## Movement",
            "",
        ]
    )
    if changes["improved"]:
        for row in changes["improved"]:
            lines.append(
                f"- Gain at @{row['cutoff']}: `{row['question_id']}` moves from rank {format_rank(row['dense_rank'])} to {format_rank(row['hybrid_rank'])}."
            )
    else:
        lines.append("- No metric-eligible cutoff improves.")
    if changes["regressed"]:
        for row in changes["regressed"]:
            lines.append(
                f"- Loss at @{row['cutoff']}: `{row['question_id']}` moves from rank {format_rank(row['dense_rank'])} to {format_rank(row['hybrid_rank'])}."
            )
    else:
        lines.append("- No metric-eligible cutoff gets worse.")
    worse_rows = [
        row
        for row in payload["supporting_rank_changes"]
        if row["metric_eligible"] and rank_is_worse(row["dense_rank"], row["hybrid_rank"])
    ]
    better_rows = [
        row
        for row in payload["supporting_rank_changes"]
        if row["metric_eligible"] and not rank_is_worse(row["dense_rank"], row["hybrid_rank"])
    ]
    lines.append(
        f"- Labeled parent ranks that get worse: {len(worse_rows)}. Ranks that get better: {len(better_rows)}."
    )
    for row in worse_rows:
        lines.append(
            f"- Worse parent `{row['parent_chunk_id']}` on `{row['question_id']}`: {format_rank(row['dense_rank'])} to {format_rank(row['hybrid_rank'])}."
        )
    lines.extend(
        [
            "",
            "## Follow-up",
            "",
            str(payload["follow_up"]),
            "",
            "## Limitations",
            "",
        ]
    )
    for limitation in payload["limitations"]:
        lines.append(f"- {limitation}")
    lines.append("")
    return "\n".join(lines)


def search_both(service, question_text: str) -> tuple[list[SearchResult], list[SearchResult]]:
    vector = service.embedding_provider.embed_query(question_text)
    count = service.vector_store.count
    hits_all = service.vector_store.search(vector, count)
    hits_top = service.vector_store.search(vector, PRODUCTION_TOP_K)
    if len(hits_all) != count or len({hit.chunk_id for hit in hits_all}) != count:
        raise RuntimeError("full dense search did not return each indexed unit once")
    if len(hits_top) != min(PRODUCTION_TOP_K, count):
        raise RuntimeError("top-20 dense search returned an unexpected count")
    return hits_all, hits_top


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    if GENERATOR_PROMPT_LIMIT != PROMPT_PASSAGE_LIMIT:
        raise RuntimeError("experiment prompt limit drifted from the generator")

    started = time.perf_counter()
    print("loading questions and units", flush=True)
    questions, ground_truth = load_official_questions()
    traces = load_trace_questions()
    catalog, order = load_catalog()
    excluded = {
        unit_id
        for unit_id, unit in catalog.items()
        if is_url_only_passage(str(unit["text"]))
    }
    file_ids = url_only_ids(
        [{"chunk_id": unit_id, "text": catalog[unit_id]["text"]} for unit_id in order],
        id_field="chunk_id",
    )
    if set(file_ids) != excluded:
        raise RuntimeError("URL-only detection did not agree with itself")
    if len(excluded) != 1:
        raise RuntimeError(f"expected one URL-only unit, found {sorted(excluded)}")

    print("loading local BGE-M3 and the current index", flush=True)
    service = create_bge_m3_service(model_path=find_local_model())
    stored_ids = service.vector_store.stored_ids()
    if service.vector_store.count != len(catalog) or stored_ids != set(catalog):
        missing = sorted(set(catalog) - stored_ids)[:5]
        extra = sorted(stored_ids - set(catalog))[:5]
        raise RuntimeError(
            f"index has {service.vector_store.count} units; unit files have {len(catalog)}. "
            f"missing sample {missing}; extra sample {extra}"
        )
    if service.vector_store.collection_name != BGE_M3_COLLECTION_NAME:
        raise RuntimeError("opened a collection other than the BGE-M3 store")

    corpus = ParentCorpus.load_many(CORPUS_PATHS)
    documents = [(unit_id, str(catalog[unit_id]["text"])) for unit_id in order]
    lexical_index = Bm25Index(documents)
    filtered_index = Bm25Index(
        [item for item in documents if item[0] not in excluded]
    )
    print(f"index units {len(catalog)}; scoring {len(questions) + len(traces)} questions", flush=True)

    official_rows: list[dict[str, object]] = []
    filtered_official: list[dict[str, object]] = []
    url_ranks: list[int] = []
    url_parent = parent_chunk_id(next(iter(excluded)))
    dense_top10_hit = False
    hybrid_top10_hit = False

    def score_question(question: Mapping[str, object], *, trace: bool) -> dict[str, object]:
        nonlocal dense_top10_hit, hybrid_top10_hit
        print(f"search {question['question_id']}", flush=True)
        hits_all, hits_top = search_both(service, str(question["question"]))
        dense_rows = annotate_dense(hits_all, catalog)
        production_rows = annotate_dense(hits_top, catalog)
        dense_by_id = {str(row["unit_id"]): row for row in dense_rows}
        lexical_rows = annotate_lexical(lexical_index.rank(str(question["question"])), catalog, dense_by_id)
        hybrid_rows = fuse_rows(dense_rows, lexical_rows)
        url_unit_rank = next(row["rank"] for row in dense_rows if row["unit_id"] in excluded)
        url_ranks.append(int(url_unit_rank))
        dense_parents = parent_ranking(dense_rows)
        hybrid_parents = parent_ranking(hybrid_rows)
        if any(row["parent_chunk_id"] == url_parent for row in dense_parents[:10]):
            dense_top10_hit = True
        if any(row["parent_chunk_id"] == url_parent for row in hybrid_parents[:10]):
            hybrid_top10_hit = True

        filtered_dense = filter_dense_rows(dense_rows, excluded)
        filtered_dense_by_id = {str(row["unit_id"]): row for row in filtered_dense}
        filtered_lexical = annotate_lexical(
            filtered_index.rank(str(question["question"])),
            catalog,
            filtered_dense_by_id,
        )
        filtered_hybrid = fuse_rows(filtered_dense, filtered_lexical)
        if not trace:
            official_rows.append(
                public_question(
                    question,
                    dense_rows,
                    lexical_rows,
                    hybrid_rows,
                    production_rows,
                )
            )
            filtered_official.append(
                {
                    "question_id": question["question_id"],
                    "metric_eligible": question["metric_eligible"],
                    "dense": judge(question, parent_ranking(filtered_dense)),
                    "hybrid": judge(question, parent_ranking(filtered_hybrid)),
                }
            )
            return {}

        target = str(question["diagnostic_target_parent_id"])
        production_parents = parent_ranking(production_rows)
        production_prompt = prompt_from_hits(question, hits_top, corpus)
        production_target = trace_parent(
            production_rows,
            production_parents,
            production_prompt,
            target,
        )
        # Production collapse stops at five parents, so a later parent has no rank.
        production_target["parent_rank"] = next(
            (
                row["rank"]
                for row in production_parents[:PROMPT_PARENT_WIDTH]
                if row["parent_chunk_id"] == target
            ),
            None,
        )
        production_target["in_passage_list"] = production_target["parent_rank"] is not None
        filtered_dense_view = method_view(
            question,
            filtered_dense,
            catalog=catalog,
            corpus=corpus,
            with_prompt=True,
            target_parent=target,
        )
        filtered_hybrid_view = method_view(
            question,
            filtered_hybrid,
            catalog=catalog,
            corpus=corpus,
            with_prompt=True,
            target_parent=target,
        )
        return {
            "question_id": question["question_id"],
            "question": question["question"],
            "category": question["category"],
            "label_source": question["label_source"],
            "label_status": question["label_status"],
            "diagnostic_target_parent_id": target,
            "relevant_parent_ids": list(question["relevant_parent_ids"]),
            "dense": method_view(
                question,
                dense_rows,
                catalog=catalog,
                corpus=corpus,
                with_prompt=True,
                parent_limit=None,
                unit_limit=TRACE_UNIT_HEAD,
                target_parent=target,
            ),
            "lexical": method_view(
                question,
                lexical_rows,
                catalog=catalog,
                corpus=corpus,
                with_prompt=True,
                parent_limit=None,
                unit_limit=TRACE_UNIT_HEAD,
                target_parent=target,
            ),
            "hybrid": method_view(
                question,
                hybrid_rows,
                catalog=catalog,
                corpus=corpus,
                with_prompt=True,
                parent_limit=None,
                unit_limit=TRACE_UNIT_HEAD,
                target_parent=target,
            ),
            "production_dense": {
                "parents": production_parents[:PROMPT_PARENT_WIDTH],
                "units": [dict(row) for row in production_rows],
                "prompt": production_prompt,
                "target": production_target,
                "top20_matches_full_prefix": [
                    str(row["unit_id"]) for row in dense_rows[:PRODUCTION_TOP_K]
                ]
                == [str(row["unit_id"]) for row in production_rows],
            },
            "filtered": {
                "dense_parent_rank": filtered_dense_view["target"]["parent_rank"],
                "hybrid_parent_rank": filtered_hybrid_view["target"]["parent_rank"],
                "dense_in_prompt": filtered_dense_view["target"]["in_final_prompt"],
                "hybrid_in_prompt": filtered_hybrid_view["target"]["in_final_prompt"],
            },
        }

    theft_payload: dict[str, object] | None = None
    for question in questions:
        score_question(question, trace=False)
    for question in traces:
        theft_payload = score_question(question, trace=True)
    if theft_payload is None:
        raise RuntimeError("trace question was not scored")

    dense_judgments = [row["dense"]["judgment"] for row in official_rows]
    lexical_judgments = [row["lexical"]["judgment"] for row in official_rows]
    hybrid_judgments = [row["hybrid"]["judgment"] for row in official_rows]
    production_judgments = [row["production_dense"]["judgment"] for row in official_rows]
    changes = cutoff_changes(dense_judgments, hybrid_judgments)
    rank_changes = supporting_rank_changes(dense_judgments, hybrid_judgments)
    filtered_dense_recall = recall_totals([row["dense"] for row in filtered_official])
    filtered_hybrid_recall = recall_totals([row["hybrid"] for row in filtered_official])
    broad_dense_recall = recall_totals(dense_judgments)
    broad_hybrid_recall = recall_totals(hybrid_judgments)
    recall_matches = (
        filtered_dense_recall["hits"] == broad_dense_recall["hits"]
        and filtered_hybrid_recall["hits"] == broad_hybrid_recall["hits"]
    )
    url_unit_id = next(iter(excluded))
    url_unit = catalog[url_unit_id]
    limitations = [
        "Reciprocal Rank Fusion uses k=60. That constant was not tuned on this question set or on the traced question.",
        "BM25 compares surface tokens. Amharic morphology and OCR spelling differences do not match unless the written form is the same.",
        "Dense similarity and BM25 are different scales. The experiment fuses ranks and does not calibrate the two scores onto one scale.",
        "The dense order is Chroma HNSW over cosine distance. Asking for every unit can still differ from a top-20 query.",
        "The traced question's supporting parent comes from manual-review-questions-20.json. That file is still awaiting human review and is not part of ground-truth-v3.",
        "Recall@10 is measured on the full parent order. Live answers still receive only the first five parents from a 20-unit search, then at most three passages.",
        "Parent score is the score of the first unit of that parent, not a sum across sibling units.",
        "The URL-only page stays in the source corpus and in the vector index. Dropping it here does not change those files.",
        "No answer text was generated, so this run does not show whether a higher rank would change an answer.",
        "One traced question is not evidence for changing the production retriever.",
    ]
    payload: dict[str, object] = {
        "experiment": "dense BGE-M3 versus reciprocal rank fusion with BM25",
        "production_retrieval_modified": False,
        "generator_called": False,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "configuration": {
            "dense_model": service.embedding_provider.model_name,
            "collection_name": service.vector_store.collection_name,
            "vector_store": "backend/data/vectorstore/bge-m3-units",
            "unit_pool": "all indexed units",
            "production_top_k": PRODUCTION_TOP_K,
            "parent_collapse": "first unique parent",
            "prompt_parent_width": PROMPT_PARENT_WIDTH,
            "prompt_passage_limit": GENERATOR_PROMPT_LIMIT,
            "bm25": {"k1": BM25_K1, "b": BM25_B, "idf": "ln(1 + (N - df + 0.5) / (df + 0.5))"},
            "rrf": {"k": RRF_K, "formula": "sum 1 / (k + rank)"},
            "ground_truth": ground_truth["benchmark_version"],
            "question_file": ground_truth["question_file"],
        },
        "index": {
            "unit_count": len(catalog),
            "stored_count": service.vector_store.count,
            "ids_match_unit_files": True,
        },
        "questions": official_rows,
        "broad_dense_recall": broad_dense_recall,
        "broad_lexical_recall": recall_totals(lexical_judgments),
        "broad_hybrid_recall": broad_hybrid_recall,
        "production_dense_recall": recall_totals(production_judgments, cutoffs=(3, 5)),
        "broad_top5_match_count": sum(
            1 for row in official_rows if row["broad_top5_matches_production"]
        ),
        "top20_prefix_match_count": sum(
            1 for row in official_rows if row["top20_matches_full_prefix"]
        ),
        "cutoff_changes": changes,
        "supporting_rank_changes": rank_changes,
        "theft_question": theft_payload,
        "url_only_filter": {
            "unit_id": url_unit_id,
            "parent_chunk_id": url_parent,
            "text": url_unit["text"],
            "page_start": url_unit["page_start"],
            "page_end": url_unit["page_end"],
            "source_quality_score": url_unit["source_quality_score"],
            "source_corpus_modified": False,
            "index_modified": False,
            "best_dense_rank": min(url_ranks),
            "worst_dense_rank": max(url_ranks),
            "in_dense_top10": dense_top10_hit,
            "in_hybrid_top10": hybrid_top10_hit,
            "filtered_dense_recall": filtered_dense_recall,
            "filtered_hybrid_recall": filtered_hybrid_recall,
            "recall_matches_unfiltered": recall_matches,
            "theft_dense_parent_rank": theft_payload["filtered"]["dense_parent_rank"],
            "theft_hybrid_parent_rank": theft_payload["filtered"]["hybrid_parent_rank"],
            "theft_dense_in_prompt": theft_payload["filtered"]["dense_in_prompt"],
            "theft_hybrid_in_prompt": theft_payload["filtered"]["hybrid_in_prompt"],
        },
        "follow_up": follow_up_text(changes, rank_changes),
        "limitations": limitations,
    }
    write_text(
        OUTPUT_JSON,
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
    )
    write_text(OUTPUT_REPORT, render_report(payload))
    dense_hits = broad_dense_recall["hits"]
    hybrid_hits = broad_hybrid_recall["hits"]
    print(
        "dense "
        f"@{3} {dense_hits['3']} @{5} {dense_hits['5']} @{10} {dense_hits['10']}",
        flush=True,
    )
    print(
        "hybrid "
        f"@{3} {hybrid_hits['3']} @{5} {hybrid_hits['5']} @{10} {hybrid_hits['10']}",
        flush=True,
    )
    print(
        "theft dense parent "
        f"{theft_payload['dense']['target']['parent_rank']} prompt "
        f"{theft_payload['dense']['target']['in_final_prompt']}; hybrid parent "
        f"{theft_payload['hybrid']['target']['parent_rank']} prompt "
        f"{theft_payload['hybrid']['target']['in_final_prompt']}",
        flush=True,
    )
    print(f"wrote {OUTPUT_JSON}", flush=True)
    print(f"wrote {OUTPUT_REPORT}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
