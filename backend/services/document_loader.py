
from pathlib import Path

import pymupdf


def load_pdf(file_path: str) -> list[dict]:
    documents = []

    with pymupdf.open(file_path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            text = page.get_text().strip()

            if text:
                documents.append({
                    "text": text,
                    "source": Path(file_path).name,
                    "page": page_number
                })

    return documents


def load_txt(file_path: str) -> list[dict]:
    path = Path(file_path)

    text = path.read_text(
        encoding="utf-8"
    ).strip()

    if not text:
        return []

    return [{
        "text": text,
        "source": path.name,
        "page": 1
    }]


def load_document(file_path: str) -> list[dict]:
    extension = Path(file_path).suffix.lower()

    if extension == ".pdf":
        return load_pdf(file_path)

    if extension == ".txt":
        return load_txt(file_path)

    raise ValueError(
        f"Unsupported file type: {extension}"
    )
