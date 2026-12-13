import csv

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from pathlib import Path

import pymupdf



def load_pdf(file_path: str) -> list[dict]:
    documents = []

    with pymupdf.open(file_path) as pdf:
        for page_index in range(pdf.page_count):
            page = pdf.load_page(page_index)
            page_number = page_index + 1

            raw_text = page.get_text("text")

            if not isinstance(raw_text, str):
                raise TypeError("Expected PDF text to be a string.")

            text = raw_text.strip()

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


def load_docx(file_path: str) -> list[dict]:

    path = Path(file_path)

    document = Document(str(path))

    text_parts = []

    for block in document.iter_inner_content():

        if isinstance(block, Paragraph):

            text = block.text.strip()

            if text:
                text_parts.append(text)

        elif isinstance(block, Table):

            for row in block.rows:

                cells = [
                    cell.text.strip()
                    for cell in row.cells
                ]

                if any(cells):
                    text_parts.append(
                        " | ".join(cells)
                    )

    text = "\n".join(text_parts).strip()

    if not text:
        return []

    return [
        {
            "text": text,
            "source": path.name,
            "page": 1
        }
    ]


def load_csv(file_path: str) -> list[dict]:

    path = Path(file_path)

    documents = []

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as csv_file:

        reader = csv.DictReader(csv_file)

        if not reader.fieldnames:
            return []

        headers = reader.fieldnames

        if (
            any(not header.strip() for header in headers)
            or len(set(headers)) != len(headers)
        ):
            raise ValueError(
                "CSV headers must be unique and non-empty."
            )

        for row_number, row in enumerate(
            reader,
            start=1
        ):

            if None in row or any(
                value is None for value in row.values()
            ):
                raise ValueError(
                    f"Invalid CSV data at row {row_number}."
                )

            text_parts = []

            for column, value in row.items():

                if value and value.strip():

                    text_parts.append(
                        f"{column.strip()}: {value.strip()}"
                    )

            if not text_parts:
                continue

            text = "\n".join(text_parts)

            documents.append(
                {
                    "text": text,
                    "source": path.name,
                    "page": row_number
                }
            )

    return documents


def load_document(file_path: str) -> list[dict]:
    extension = Path(file_path).suffix.lower()

    if extension == ".pdf":
        return load_pdf(file_path)

    if extension == ".txt":
        return load_txt(file_path)

    if extension == ".docx":
        return load_docx(file_path)

    if extension == ".csv":
        return load_csv(file_path)

    raise ValueError(
        f"Unsupported file type: {extension}"
    )
