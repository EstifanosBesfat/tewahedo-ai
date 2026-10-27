"""Quick check of live vector store contents without loading embeddings."""

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

import chromadb
from collections import Counter

VECTOR_STORE_PATH = BACKEND_ROOT / "data" / "vectorstore" / "bge-m3-units"
COLLECTION_NAME = "tewahedo_bge_m3_dense_v1"

def main():
    if not VECTOR_STORE_PATH.exists():
        print(f"Vector store not found: {VECTOR_STORE_PATH}")
        return
    
    client = chromadb.PersistentClient(path=str(VECTOR_STORE_PATH))
    
    try:
        collection = client.get_collection(COLLECTION_NAME)
    except Exception as e:
        print(f"Collection '{COLLECTION_NAME}' not found: {e}")
        return
    
    count = collection.count()
    print(f"Total vectors in collection '{COLLECTION_NAME}': {count}")
    
    if count == 0:
        print("Collection is empty.")
        return
    
    # Get all metadata
    result = collection.get(include=["metadatas"])
    metadatas = result.get("metadatas", [])
    
    # Count by document_id
    doc_counter = Counter(m.get("document_id", "UNKNOWN") for m in metadatas)
    
    print("\nDocument distribution:")
    for doc_id, doc_count in sorted(doc_counter.items()):
        print(f"  {doc_id}: {doc_count} units")
    
    # Check extraction methods
    extraction_counter = Counter(m.get("extraction_method", "UNKNOWN") for m in metadatas)
    print("\nExtraction methods:")
    for method, method_count in sorted(extraction_counter.items()):
        print(f"  {method}: {method_count} units")

if __name__ == "__main__":
    main()
