"""Read the markdown documents, split them into chunks, and index them in ChromaDB."""
from dataclasses import dataclass
from pathlib import Path

import chromadb

from kadoon_ai.config import CHROMA_DIR, COLLECTION_NAME, KNOWLEDGE_DIR

MAX_CHUNK_CHARS = 1200  # safety limit: sections longer than this get split further


@dataclass
class Chunk:
    """A chunk ready to be stored: id, text, and metadata for citations/filtering."""

    chunk_id: str
    text: str
    metadata: dict


def split_into_sections(markdown: str) -> tuple[str, list[tuple[str, str]]]:
    """Return (document title, [(section heading, section body), ...]).

    The title is the line starting with '# '. Each section starts at a '## ' line.
    Text before the first '## ' (like the MOCK DATA note) is ignored.
    """
    title = ""
    sections: list[tuple[str, str]] = []
    current_heading: str | None = None
    current_lines: list[str] = []

    for line in markdown.splitlines():
        if line.startswith("## "):
            if current_heading is not None:  # close the previous section
                sections.append((current_heading, "\n".join(current_lines).strip()))
            current_heading = line[3:].strip()
            current_lines = []
        elif line.startswith("# ") and not title:
            title = line[2:].strip()
        elif current_heading is not None:
            current_lines.append(line)

    if current_heading is not None:  # close the last section
        sections.append((current_heading, "\n".join(current_lines).strip()))
    return title, sections


def split_long_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split text at paragraph breaks so no piece is longer than max_chars."""
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    current = ""
    for paragraph in text.split("\n\n"):
        if current and len(current) + len(paragraph) + 2 > max_chars:
            pieces.append(current.strip())
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}" if current else paragraph
    if current.strip():
        pieces.append(current.strip())
    return pieces


def build_chunks() -> list[Chunk]:
    """Walk data/knowledge/<sector>/*.md and turn every section into a Chunk."""
    chunks: list[Chunk] = []
    for sector_dir in sorted(KNOWLEDGE_DIR.iterdir()):
        if not sector_dir.is_dir():
            continue
        sector = sector_dir.name  # "dental" or "beauty"
        for md_file in sorted(sector_dir.glob("*.md")):
            markdown = md_file.read_text(encoding="utf-8")
            title, sections = split_into_sections(markdown)
            for heading, body in sections:
                for part_number, part in enumerate(split_long_text(body), start=1):
                    # Put title + heading in the embedded text to help retrieval.
                    text = f"{title} - {heading}\n{part}"
                    chunks.append(
                        Chunk(
                            chunk_id=f"{sector}/{md_file.name}::{heading}::{part_number}",
                            text=text,
                            metadata={
                                "source": md_file.name,
                                "section": heading,
                                "sector": sector,
                            },
                        )
                    )
    return chunks


def ingest() -> int:
    """Rebuild the vector index from scratch. Returns the number of chunks stored."""
    chunks = build_chunks()
    if not chunks:
        raise RuntimeError(f"No documents found under {KNOWLEDGE_DIR}")

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try:
        client.delete_collection(COLLECTION_NAME)  # start clean
    except Exception:
        pass  # first run: nothing to delete

    collection = client.create_collection(
        COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},  # use cosine distance
    )
    collection.add(
        ids=[c.chunk_id for c in chunks],
        documents=[c.text for c in chunks],
        metadatas=[c.metadata for c in chunks],
    )

    # Print a per-file summary so you can see what was indexed.
    per_file: dict[str, int] = {}
    for c in chunks:
        key = f"{c.metadata['sector']}/{c.metadata['source']}"
        per_file[key] = per_file.get(key, 0) + 1
    for name, count in per_file.items():
        print(f"{name}: {count} chunks")
    print(f"Indexed {len(chunks)} chunks into '{COLLECTION_NAME}' at {CHROMA_DIR}")
    return len(chunks)


if __name__ == "__main__":
    ingest()