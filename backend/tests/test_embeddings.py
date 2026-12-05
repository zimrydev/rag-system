
from pathlib import Path

from services.document_loader import load_document
from services.chunking import chunk_documents
from services.embeddings import (
    generate_embeddings,
    generate_query_embedding
)


BASE_DIR = Path(__file__).resolve().parents[1]

file_path = BASE_DIR / "uploads" / "sample.txt"

documents = load_document(str(file_path))

chunks = chunk_documents(
    documents,
    chunk_size=150,
    chunk_overlap=30
)

texts = [chunk["text"] for chunk in chunks]

embeddings = generate_embeddings(texts)

print("\nTotal chunks:", len(chunks))
print("Total embeddings:", len(embeddings))

print("Embedding dimensions:", len(embeddings[0]))

print("\nFirst 10 embedding values:")
print(embeddings[0][:10])

query = "What is the monthly rental?"

query_embedding = generate_query_embedding(query)

print("\nQuery:", query)
print("Query dimensions:", len(query_embedding))

assert len(embeddings) == len(chunks)

assert all(
    len(embedding) == 384
    for embedding in embeddings
)

assert len(query_embedding) == 384

print("\nAll embedding checks passed.")
