#!/usr/bin/env python3
"""
Phase 1: Read-only verification of meron and halewotegziabher in BGE-M3 index.

Checks whether the expected retrieval units are already indexed.
Does NOT perform any indexing, deletion, or modification.
"""
import json
import sys
from pathlib import Path

# Set UTF-8 encoding for console output
sys.stdout.reconfigure(encoding='utf-8')

import chromadb


def load_expected_unit_ids(json_path: Path) -> list[str]:
    """Load chunk_id values from a retrieval units JSON file."""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # The JSON structure has a top-level 'units' array
    unit_ids = [unit['chunk_id'] for unit in data['units']]
    print(f"  Loaded {len(unit_ids)} unit IDs from {json_path.name}")
    return unit_ids


def get_indexed_ids_by_prefix(client: chromadb.ClientAPI, collection_name: str, prefix: str) -> set[str]:
    """Get all IDs from the collection that start with the given prefix."""
    collection = client.get_collection(name=collection_name)
    
    # Get all records - Chroma returns them in batches
    all_results = collection.get(include=[])  # We only need IDs
    all_ids = all_results['ids']
    
    # Filter by prefix
    matching_ids = {id_ for id_ in all_ids if id_.startswith(prefix)}
    return matching_ids


def verify_document_coverage(doc_name: str, expected_ids: list[str], indexed_ids: set[str]) -> bool:
    """Compare expected vs indexed IDs for a single document. Return True if perfect match."""
    expected_set = set(expected_ids)
    
    missing = expected_set - indexed_ids
    extra = indexed_ids - expected_set
    
    print(f"\n{doc_name}:")
    print(f"  Expected: {len(expected_set)} units")
    print(f"  Indexed:  {len(indexed_ids)} units")
    
    if not missing and not extra:
        print(f"  ✓ PERFECT MATCH")
        return True
    
    if missing:
        print(f"  ✗ MISSING {len(missing)} units:")
        for unit_id in sorted(missing)[:10]:  # Show first 10
            print(f"    - {unit_id}")
        if len(missing) > 10:
            print(f"    ... and {len(missing) - 10} more")
    
    if extra:
        print(f"  ⚠ EXTRA {len(extra)} units in index:")
        for unit_id in sorted(extra)[:10]:  # Show first 10
            print(f"    + {unit_id}")
        if len(extra) > 10:
            print(f"    ... and {len(extra) - 10} more")
    
    return False


def main():
    print("=" * 70)
    print("PHASE 1: Verify Index Coverage for meron and halewotegziabher")
    print("=" * 70)
    
    # Paths
    repo_root = Path(__file__).parent.parent.parent
    processed_dir = repo_root / 'backend' / 'data' / 'processed'
    vectorstore_path = repo_root / 'backend' / 'data' / 'vectorstore' / 'bge-m3-units'
    
    # Load expected IDs
    print("\n1. Loading expected retrieval unit IDs...")
    meron_ids = load_expected_unit_ids(processed_dir / 'meron.retrieval-units.json')
    halewote_ids = load_expected_unit_ids(processed_dir / 'halewotegziabher.retrieval-units.json')
    
    # Connect to Chroma (read-only)
    print(f"\n2. Connecting to Chroma vector store...")
    print(f"   Path: {vectorstore_path}")
    client = chromadb.PersistentClient(path=str(vectorstore_path))
    collection_name = "tewahedo_bge_m3_dense_v1"
    
    # Get indexed IDs
    print(f"\n3. Reading indexed IDs from collection '{collection_name}'...")
    meron_indexed = get_indexed_ids_by_prefix(client, collection_name, "meron:")
    halewote_indexed = get_indexed_ids_by_prefix(client, collection_name, "halewotegziabher:")
    commandments_indexed = get_indexed_ids_by_prefix(client, collection_name, "10commandments:")
    
    print(f"   Found {len(meron_indexed)} meron: IDs")
    print(f"   Found {len(halewote_indexed)} halewotegziabher: IDs")
    print(f"   Found {len(commandments_indexed)} 10commandments: IDs")
    
    # Safety check: 10commandments should be 182
    print(f"\n4. Safety check: 10commandments count...")
    EXPECTED_COMMANDMENTS = 182
    if len(commandments_indexed) != EXPECTED_COMMANDMENTS:
        print(f"   ✗ WARNING: Expected {EXPECTED_COMMANDMENTS} 10commandments units, found {len(commandments_indexed)}")
        print(f"   ⚠ Index may be corrupted. DO NOT proceed to Phase 2.")
        commandments_ok = False
    else:
        print(f"   ✓ 10commandments count is correct: {EXPECTED_COMMANDMENTS}")
        commandments_ok = True
    
    # Compare expected vs indexed
    print(f"\n5. Comparing expected vs indexed...")
    meron_match = verify_document_coverage("meron", meron_ids, meron_indexed)
    halewote_match = verify_document_coverage("halewotegziabher", halewote_ids, halewote_indexed)
    
    # Final decision
    print("\n" + "=" * 70)
    print("DECISION:")
    print("=" * 70)
    
    if meron_match and halewote_match and commandments_ok:
        print("✓ PERFECT MATCH")
        print("  - meron: 6/6 units")
        print("  - halewotegziabher: 9/9 units")
        print("  - 10commandments: 182/182 units")
        print("\nRecommendation: SKIP Phase 2 indexing. Proceed to Phase 3 testing.")
        return 0
    
    elif not commandments_ok:
        print("✗ STOP")
        print(f"  - 10commandments count is {len(commandments_indexed)}, expected {EXPECTED_COMMANDMENTS}")
        print("\nRecommendation: DO NOT proceed. Investigate index corruption.")
        return 2
    
    else:
        print("⚠ GAPS DETECTED")
        if not meron_match:
            print(f"  - meron: {len(set(meron_ids) - meron_indexed)} missing, {len(meron_indexed - set(meron_ids))} extra")
        if not halewote_match:
            print(f"  - halewotegziabher: {len(set(halewote_ids) - halewote_indexed)} missing, {len(halewote_indexed - set(halewote_ids))} extra")
        print(f"  - 10commandments: {len(commandments_indexed)}/{EXPECTED_COMMANDMENTS} ✓")
        print("\nRecommendation: Proceed to Phase 2 indexing to restore coverage.")
        return 1


if __name__ == '__main__':
    sys.exit(main())
