
from pathlib import Path
from threading import Lock

from fastapi import UploadFile

from services.ingestion_service import ingest_document


BASE_DIR = Path(__file__).resolve().parents[1]

UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx", ".csv"}

MAX_FILE_SIZE = 10 * 1024 * 1024

READ_SIZE = 1024 * 1024

_upload_lock = Lock()


class UploadValidationError(ValueError):
    pass


class DuplicateFileError(ValueError):
    pass


class FileTooLargeError(ValueError):
    pass


def validate_filename(filename: str) -> str:

    if not filename:
        raise UploadValidationError(
            "Filename is required."
        )

    if (
        "/" in filename
        or "\\" in filename
        or ":" in filename
        or filename in {".", ".."}
        or filename.endswith((" ", "."))
        or any(ord(char) < 32 for char in filename)
        or any(char in '<>"|?*' for char in filename)
    ):
        raise UploadValidationError(
            "Invalid filename."
        )

    if len(filename) > 150:
        raise UploadValidationError(
            "Filename is too long."
        )

    path = Path(filename)

    reserved_names = {
        "CON", "PRN", "AUX", "NUL",
        *{f"COM{i}" for i in range(1, 10)},
        *{f"LPT{i}" for i in range(1, 10)}
    }

    if filename.split(".")[0].upper() in reserved_names:
        raise UploadValidationError(
            "Reserved filename is not allowed."
        )

    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise UploadValidationError(
             "Only PDF, TXT, DOCX and CSV files are supported."
        )

    return path.name


def upload_and_ingest(file: UploadFile) -> dict:

    filename = validate_filename(file.filename or "")

    file_path = UPLOAD_DIR / filename

    with _upload_lock:

        if file_path.exists():
            raise DuplicateFileError(
                "A file with this name already exists."
            )

        total_size = 0
        created = False

        try:

            with file_path.open("xb") as destination:

                created = True

                while True:

                    data = file.file.read(READ_SIZE)

                    if not data:
                        break

                    total_size += len(data)

                    if total_size > MAX_FILE_SIZE:
                        raise FileTooLargeError(
                            "Maximum file size is 10 MB."
                        )

                    destination.write(data)

            if total_size == 0:
                raise UploadValidationError(
                    "The uploaded file is empty."
                )

            result = ingest_document(str(file_path))

            return {
                **result,
                "file_size_bytes": total_size,
                "message": "Document uploaded and indexed successfully."
            }

        except Exception:

            if created:
                file_path.unlink(missing_ok=True)

            raise
