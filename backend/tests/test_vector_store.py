
from pathlib import Path

from services.document_loader import load_document
from services.chunking import chunk_documents

from services.vector_store import (
    add_chunks,
    search_chunks,
    get_chunk_count
)


BASE_DIR = Path(__file__).resolve().parents[1]

file_path = BASE_DIR / "uploads" / "sample.txt"

documents = load_document(str(file_path))

chunks = chunk_documents(
    documents,
    chunk_size=150,
    chunk_overlap=30
)

print("Total generated chunks:", len(chunks))

added = add_chunks(chunks)

print("Chunks processed:", added)
print("Total stored chunks:", get_chunk_count())

questions = [
    "What is the monthly rental?",
    "What is the maximum download speed?",
    "What is the customer support reference code?",
    "What is the minimum contract period?"
]

for question in questions:

    print("\n" + "=" * 60)
    print("Question:", question)

    results = search_chunks(
        question,
        top_k=2
    )

    for index, result in enumerate(
        results,
        start=1
    ):

        print("\nResult:", index)
        print("Source:", result["source"])
        print("Page:", result["page"])
        print("Chunk:", result["chunk_index"])

        print(
            "Distance:",
            round(result["distance"], 4)
        )

        print("Content:")
        print(result["text"])

    assert len(results) > 0


expected_answers = [
    "3,750",
    "75 Mbps",
    "ZIM-RAG-7821",
    "12 months"
]

for question, expected in zip(
    questions,
    expected_answers
):

    results = search_chunks(
        question,
        top_k=2
    )

    assert any(
        expected in result["text"]
        for result in results
    ), f"Expected content not retrieved: {expected}"


print("\nAll vector storage and retrieval checks passed.")
