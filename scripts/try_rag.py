"""Try the retriever. Run from the project root:

    python -m scripts.try_rag                      (runs the built-in sample questions)
    python -m scripts.try_rag "your question" dental
"""
import sys

from kadoon_ai.rag.retriever import is_confident, retrieve

SAMPLES = [
    ("What should I do after having a tooth pulled?", "dental"),
    ("Can I cancel my appointment?", "dental"),
    ("Is there a sulfate free shampoo for colored hair?", "beauty"),
    ("How long does delivery take?", "beauty"),
    ("Do you offer braces for children?", "dental"),   # not in our documents
    ("Do you sell perfume?", "beauty"),                # not in our documents
]


def show(question: str, sector: str | None) -> None:
    chunks = retrieve(question, sector)
    verdict = "CONFIDENT" if is_confident(chunks) else "WEAK -> would escalate"
    print(f"\nQ: {question}   [sector={sector}]")
    print(f"   verdict: {verdict}")
    for rank, chunk in enumerate(chunks, start=1):
        print(f"   {rank}. distance={chunk.distance:.3f}  [{chunk.citation}]")


if __name__ == "__main__":
    if len(sys.argv) >= 2:
        show(sys.argv[1], sys.argv[2] if len(sys.argv) >= 3 else None)
    else:
        for question, sector in SAMPLES:
            show(question, sector)