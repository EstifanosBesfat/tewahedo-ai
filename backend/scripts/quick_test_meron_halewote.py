#!/usr/bin/env python3
"""Quick test: Check if meron and halewotegziabher questions now work."""
import sys
from pathlib import Path

# Set UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.answers.gemini import gemini_provider_from_env
from app.answers.passages import ParentCorpus, passages_from_search_results
from app.answers.schemas import AnswerGenerationRequest
from app.retrieval.runtime import create_bge_m3_service

# Test questions that should now work
TEST_CASES = [
    ("set20-direct-03", "ሜሮን ምንድን ነው?", "meron"),
    ("set20-direct-04", "ማጥመቅ፣ ሜሮን መቀባትና ማቁረብ የሚችለው ማን ነው?", "meron"),
    ("set20-direct-05", "«አግዚአብሔር» የሚለው ስም ትርጉሙ ምንድን ነው?", "halewotegziabher"),
]

PROCESSED = BACKEND_ROOT / "data" / "processed"
CORPUS_PATHS = [
    PROCESSED / "10commandments.chunks.json",
    PROCESSED / "meron.chunks.json",
    PROCESSED / "halewotegziabher.chunks.json",
]


def main():
    print("=" * 70)
    print("Quick Test: meron and halewotegziabher Retrieval")
    print("=" * 70)
    print()
    
    print("Initializing...")
    provider = gemini_provider_from_env()
    corpus = ParentCorpus.load_many(CORPUS_PATHS)
    service = create_bge_m3_service()
    print(f"Ready. Testing {len(TEST_CASES)} questions.\n")
    
    passed = 0
    failed = 0
    
    for question_id, question, expected_doc in TEST_CASES:
        print(f"[{question_id}] {question}")
        print(f"  Expected document: {expected_doc}")
        
        # Retrieve passages
        results = service.search(question, top_k=20)
        passages = passages_from_search_results(results, corpus)
        
        # Check if we got the expected document in top results
        top_docs = [p.document_id for p in passages[:5]]
        has_expected = expected_doc in top_docs
        
        print(f"  Top 5 docs: {top_docs}")
        print(f"  Contains {expected_doc}: {has_expected}")
        
        # Generate answer
        answer = provider.generate(
            AnswerGenerationRequest(
                question_id=question_id,
                question=question,
                language="am",
                passages=passages,
            )
        )
        
        print(f"  Abstained: {answer.abstained}")
        if answer.citations:
            cite_docs = {c.document_id for c in answer.citations}
            print(f"  Cited documents: {cite_docs}")
            has_expected_cite = expected_doc in cite_docs
        else:
            print(f"  Cited documents: (none)")
            has_expected_cite = False
        
        # Success if not abstained AND cited expected doc
        if not answer.abstained and has_expected_cite:
            print(f"  ✓ PASS")
            passed += 1
        else:
            print(f"  ✗ FAIL")
            failed += 1
            if answer.abstained:
                print(f"    Reason: Abstained ({answer.abstention_code})")
            elif not has_expected_cite:
                print(f"    Reason: Did not cite {expected_doc}")
        
        print()
    
    print("=" * 70)
    print(f"Results: {passed}/{len(TEST_CASES)} passed, {failed}/{len(TEST_CASES)} failed")
    print("=" * 70)
    
    if passed == len(TEST_CASES):
        print("\n✓ All meron/halewotegziabher questions work correctly!")
        return 0
    else:
        print(f"\n⚠ {failed} question(s) still failing")
        return 1


if __name__ == "__main__":
    sys.exit(main())
