
from pathlib import Path

from services.document_loader import load_document


BASE_DIR = Path(__file__).resolve().parents[1]

file_path = BASE_DIR / "uploads" / "sample.txt"

documents = load_document(str(file_path))

for document in documents:
    print("Source:", document["source"])
    print("Page:", document["page"])
    print("Content:")
    print(document["text"])
    print("-" * 50)
