
from pathlib import Path

from services.document_loader import load_document


BASE_DIR = Path(__file__).resolve().parents[1]

file_path = BASE_DIR / "uploads" / "telecom_test.pdf"

documents = load_document(str(file_path))

print("Total extracted pages:", len(documents))

for document in documents:

    print("\n" + "=" * 60)

    print("Source:", document["source"])
    print("Page:", document["page"])
    print("Characters:", len(document["text"]))

    print("\nContent:")
    print(document["text"])


assert len(documents) == 2

assert documents[0]["page"] == 1

assert documents[1]["page"] == 2

assert "5,490" in documents[0]["text"]

assert "NOVA-TECH-9632" in documents[1]["text"]

assert "18 months" in documents[1]["text"]

assert all(
    document["source"] == "telecom_test.pdf"
    for document in documents
)

print("\nAll PDF extraction checks passed.")
