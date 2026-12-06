
from pathlib import Path

from services.document_loader import load_document
from services.chunking import chunk_documents
from services.vector_store import add_chunks


def ingest_document(
    file_path: str,
    chunk_size: int = 500,
    chunk_overlap: int = 100
) -> dict:

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Document not found: {path.name}"
        )

    documents = load_document(str(path))

    if not documents:
        raise ValueError(
            "No readable text found in the document."
        )

    chunks = chunk_documents(
        documents,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )

    if not chunks:
        raise ValueError(
            "No valid text chunks were generated."
        )

    processed_chunks = add_chunks(chunks)

    return {
        "filename": path.name,
        "pages_processed": len(documents),
        "chunks_generated": len(chunks),
        "chunks_processed": processed_chunks,
        "status": "success"
    }
