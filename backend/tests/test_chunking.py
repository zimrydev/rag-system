
from pathlib import Path

from services.document_loader import load_document
from services.chunking import chunk_documents


BASE_DIR = Path(__file__).resolve().parents[1]

file_path = BASE_DIR / "uploads" / "sample.txt"

documents = load_document(str(file_path))

chunks = chunk_documents(
    documents,
    chunk_size=150,
    chunk_overlap=30
)

print("Total documents:", len(documents))
print("Total chunks:", len(chunks))

for chunk in chunks:

    print("-" * 50)
    print("Chunk index:", chunk["chunk_index"])
    print("Source:", chunk["source"])
    print("Page:", chunk["page"])
    print("Length:", len(chunk["text"]))
    print("Content:")
    print(chunk["text"])


assert len(chunks) > 1
assert all(len(c["text"]) <= 150 for c in chunks)
assert all(c["source"] == "sample.txt" for c in chunks)

print("\nAll chunking checks passed.")
