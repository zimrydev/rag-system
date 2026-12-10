
import csv

from html import escape
from zipfile import ZipFile

from fastapi.responses import Response, HTMLResponse

from services.upload_service import (
    validate_filename,
    MAX_FILE_SIZE
)

from services.deletion_service import (
    validate_document_source,
    SourceNotFoundError,
    SourceValidationError
)

from services.vector_store import get_source_chunk_ids
from services.document_loader import load_docx


MAX_PREVIEW_CHARACTERS = 200_000
MAX_CSV_ROWS = 500
MAX_CSV_COLUMNS = 50
MAX_DOCX_UNCOMPRESSED_SIZE = 50 * 1024 * 1024


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer"
}


def get_viewable_document(source: str):

    filename = validate_filename(source)

    file_path = validate_document_source(filename)

    if not get_source_chunk_ids(filename):
        raise SourceNotFoundError(
            "Document source was not found."
        )

    if not file_path.exists():
        raise SourceNotFoundError(
            "Original document file was not found."
        )

    if not file_path.is_file():
        raise SourceValidationError(
            "Document path is not a regular file."
        )

    if file_path.stat().st_size > MAX_FILE_SIZE:
        raise SourceValidationError(
            "Document exceeds the viewing size limit."
        )

    return file_path


def build_preview_html(
    filename: str,
    content: str,
    description: str
) -> str:

    safe_filename = escape(filename)
    safe_description = escape(description)

    return f"""
    <!DOCTYPE html>
    <html lang="en">

    <head>
        <meta charset="UTF-8">

        <meta name="viewport"
              content="width=device-width, initial-scale=1.0">

        <title>{safe_filename}</title>

        <style>
            * {{
                box-sizing: border-box;
            }}

            body {{
                margin: 0;
                padding: 32px 16px;
                background: #f1f5f9;
                color: #1e293b;
                font-family: Arial, sans-serif;
            }}

            .container {{
                max-width: 1200px;
                margin: 0 auto;
            }}

            .header {{
                background: #0f172a;
                color: #ffffff;
                padding: 24px;
                border-radius: 12px;
                margin-bottom: 20px;
            }}

            .header h1 {{
                margin: 10px 0;
                font-size: 24px;
                overflow-wrap: anywhere;
            }}

            .header p {{
                color: #cbd5e1;
                margin: 8px 0 0;
            }}

            .document {{
                background: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
                padding: 24px;
                overflow-x: auto;
            }}

            .document-text {{
                white-space: pre-wrap;
                overflow-wrap: anywhere;
                line-height: 1.8;
                font-size: 15px;
            }}

            table {{
                width: 100%;
                border-collapse: collapse;
                font-size: 14px;
            }}

            th, td {{
                padding: 12px;
                border: 1px solid #e2e8f0;
                text-align: left;
                overflow-wrap: anywhere;
                min-width: 100px;
            }}

            th {{
                background: #1e293b;
                color: white;
            }}

            tr:nth-child(even) {{
                background: #f8fafc;
            }}

            .notice {{
                padding: 12px;
                margin-top: 16px;
                background: #fef3c7;
                color: #92400e;
                border-radius: 8px;
            }}

            .footer {{
                margin-top: 20px;
                color: #64748b;
                text-align: center;
                font-size: 13px;
            }}
        </style>
    </head>

    <body>
        <main class="container">

            <header class="header">
                <small>RAG Knowledge Assistant</small>
                <h1>{safe_filename}</h1>
                <p>{safe_description}</p>
            </header>

            <section class="document">
                {content}
            </section>

            <footer class="footer">
                Read-only knowledge source preview
            </footer>

        </main>
    </body>

    </html>
    """


def create_html_response(
    filename: str,
    content: str,
    description: str
):

    return HTMLResponse(
        content=build_preview_html(
            filename,
            content,
            description
        ),
        headers={
            **SECURITY_HEADERS,
            "Content-Security-Policy": (
                "default-src 'none'; "
                "style-src 'unsafe-inline'; "
                "base-uri 'none'; "
                "form-action 'none'; "
                "frame-ancestors 'none'; "
                "sandbox"
            )
        }
    )


def create_docx_preview(file_path):

    # Limit expanded ZIP size before parsing DOCX.
    with ZipFile(file_path) as archive:

        total_size = sum(
            item.file_size
            for item in archive.infolist()
        )

        if total_size > MAX_DOCX_UNCOMPRESSED_SIZE:
            raise SourceValidationError(
                "Word document exceeds the preview limit."
            )

    documents = load_docx(str(file_path))

    text = "\n\n".join(
        document["text"]
        for document in documents
    )

    truncated = len(text) > MAX_PREVIEW_CHARACTERS

    text = text[:MAX_PREVIEW_CHARACTERS]

    content = (
        '<div class="document-text">'
        f'{escape(text or "No readable text found.")}'
        '</div>'
    )

    if truncated:
        content += (
            '<p class="notice">'
            'Preview truncated because of the size limit.'
            '</p>'
        )

    return create_html_response(
        file_path.name,
        content,
        "Word document - extracted text preview"
    )


def create_csv_preview(file_path):

    table_parts = ["<table>"]

    truncated = False
    character_count = 0

    with file_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as csv_file:

        reader = csv.reader(csv_file)

        for row_index, row in enumerate(reader):

            if row_index > MAX_CSV_ROWS:
                truncated = True
                break

            if len(row) > MAX_CSV_COLUMNS:
                truncated = True

            visible_cells = row[:MAX_CSV_COLUMNS]

            row_size = sum(
                len(cell)
                for cell in visible_cells
            )

            if (
                character_count + row_size
                > MAX_PREVIEW_CHARACTERS
            ):
                truncated = True
                break

            character_count += row_size

            tag = "th" if row_index == 0 else "td"

            cells = "".join(
                f"<{tag}>{escape(cell)}</{tag}>"
                for cell in visible_cells
            )

            table_parts.append(
                f"<tr>{cells}</tr>"
            )

    table_parts.append("</table>")

    content = "".join(table_parts)

    if truncated:
        content += (
            '<p class="notice">'
            'Preview limited by row, column or text size.'
            '</p>'
        )

    return create_html_response(
        file_path.name,
        content,
        "CSV document - table preview"
    )


def view_document(source: str):

    file_path = get_viewable_document(source)

    extension = file_path.suffix.lower()

    if extension in {".pdf", ".txt"}:

        # Read a bounded amount into memory.
        with file_path.open("rb") as document:
            content = document.read(MAX_FILE_SIZE + 1)

        if len(content) > MAX_FILE_SIZE:
            raise SourceValidationError(
                "Document exceeds the viewing size limit."
            )

        media_type = (
            "application/pdf"
            if extension == ".pdf"
            else "text/plain"
        )

        return Response(
            content=content,
            media_type=media_type,
            headers={
                **SECURITY_HEADERS,
                "Content-Disposition": "inline"
            }
        )

    if extension == ".docx":
        return create_docx_preview(file_path)

    if extension == ".csv":
        return create_csv_preview(file_path)

    raise SourceValidationError(
        "Unsupported document format."
    )
