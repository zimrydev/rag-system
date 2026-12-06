
from pathlib import Path

from services.ingestion_service import ingest_document
from services.vector_store import get_chunk_count
from services.vector_store import search_chunks


BASE_DIR = Path(__file__).resolve().parents[1]

file_path = BASE_DIR / "uploads" / "telecom_test.pdf"


before_count = get_chunk_count()

print("Chunks before ingestion:", before_count)

result = ingest_document(str(file_path))

print("\nIngestion result:")

for key, value in result.items():
    print(f"{key}: {value}")


after_count = get_chunk_count()

print("\nChunks after ingestion:", after_count)


assert result["status"] == "success"

assert result["pages_processed"] == 2

assert result["chunks_generated"] > 0


# Test duplicate prevention

ingest_document(str(file_path))

second_count = get_chunk_count()

assert second_count == after_count

print("Duplicate prevention: PASSED")


# Test PDF retrieval

question = (
    "What is the technical support reference "
    "code for Nova Fiber 2026?"
)

results = search_chunks(question, top_k=3)

print("\nQuestion:", question)

for index, chunk in enumerate(results, start=1):

    print("\nResult:", index)

    print("Source:", chunk["source"])
    print("Page:", chunk["page"])
    print("Distance:", round(chunk["distance"], 4))

    print("Content:")
    print(chunk["text"])


assert any(
    chunk["source"] == "telecom_test.pdf"
    and chunk["page"] == 2
    and "NOVA-TECH-9632" in chunk["text"]
    for chunk in results
)

print("\nAll PDF ingestion checks passed.")
