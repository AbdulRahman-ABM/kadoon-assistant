"""Build the vector index. Run from the project root:

    python -m scripts.ingest_docs
"""
from kadoon_ai.rag.ingest import ingest

if __name__ == "__main__":
    ingest()