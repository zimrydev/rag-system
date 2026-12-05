
import re
from pathlib import Path

from services.document_loader import load_document
from services.chunking import chunk_documents
from services.vector_store import add_chunks
from services.rag_service import answer_question


BASE_DIR = Path(__file__).resolve().parents[1]

file_path = BASE_DIR / "uploads" / "sample.txt"

documents = load_document(str(file_path))

chunks = chunk_documents(
    documents,
    chunk_size=150,
    chunk_overlap=30
)

add_chunks(chunks)


test_cases = [
    {
        "question": "What is the monthly rental?",
        "expected": "3750"
    },
    {
        "question": "What is the maximum download speed?",
        "expected": "75 Mbps"
    },
    {
        "question": "What is the customer support reference code?",
        "expected": "ZIM-RAG-7821"
    },
    {
        "question": "What is the minimum contract period?",
        "expected": "12 months"
    },
    {
        "question": "Who is the CEO of the company?",
        "expected": None
    }
]


def normalize(text):

    text = text.lower().replace(",", "")

    return re.sub(r"\s+", " ", text).strip()


passed = 0

for index, case in enumerate(test_cases, start=1):

    print("\n" + "=" * 60)

    print(f"Test {index}")

    print("Question:", case["question"])

    result = answer_question(case["question"])

    print("\nAnswer:")
    print(result["answer"])

    print("\nRetrieved sources:")

    for source in result["sources"]:

        print(
            f"[Source {source['source_id']}] "
            f"{source['source']} | "
            f"Page {source['page']} | "
            f"Chunk {source['chunk_index']} | "
            f"Distance {source['distance']}"
        )

    if case["expected"] is None:

        print("\nStatus: MANUAL REVIEW")
        print("The model should admit that the answer is unavailable.")

        continue

    actual = normalize(result["answer"])

    expected = normalize(case["expected"])

    if expected in actual:

        print("\nStatus: PASSED")
        passed += 1

    else:

        print("\nStatus: FAILED")
        print("Expected:", case["expected"])


print("\n" + "=" * 60)

print(f"Factual answer tests passed: {passed}/4")

print("Unanswerable question: Manual review required.")
