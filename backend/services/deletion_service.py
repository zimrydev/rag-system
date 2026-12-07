from urllib.parse import urlsplit
from pathlib import Path
from uuid import uuid4

from services.vector_store import (
    get_source_chunk_ids,
    delete_source_chunks,
    get_chunk_count
)


BASE_DIR = Path(__file__).resolve().parents[1]
UPLOAD_DIR = BASE_DIR / "uploads"

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".txt",
    ".docx",
    ".csv"
}


class SourceNotFoundError(ValueError):
    pass


class SourceValidationError(ValueError):
    pass


def validate_document_source(source: str) -> Path:
    """
    Validate a document filename and return
    its safe location inside the uploads folder.
    """

    if not source or not source.strip():
        raise SourceValidationError(
            "Document source cannot be empty."
        )

    if len(source) > 255:
        raise SourceValidationError(
            "Document filename is too long."
        )

    if source != source.strip():
        raise SourceValidationError(
            "Invalid document filename."
        )

    invalid_characters = '<>:"/\\|?*'

    if any(
        char in invalid_characters or ord(char) < 32
        for char in source
    ):
        raise SourceValidationError(
            "Invalid document filename."
        )

    if source in (".", "..") or source.endswith("."):
        raise SourceValidationError(
            "Invalid document filename."
        )

    if Path(source).name != source:
        raise SourceValidationError(
            "Only document filenames are allowed."
        )

    if Path(source).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise SourceValidationError(
            "Unsupported document format."
        )

    if Path(source).is_reserved():
        raise SourceValidationError(
            "Reserved document filename."
        )

    upload_root = UPLOAD_DIR.resolve()

    candidate = upload_root / source

    if candidate.is_symlink():
        raise SourceValidationError(
            "Symbolic links are not allowed."
        )

    file_path = candidate.resolve()

    if file_path.parent != upload_root:
        raise SourceValidationError(
            "Invalid document location."
        )

    return file_path


def delete_document(source: str) -> dict:
    """
    Remove an indexed document and its uploaded
    file, if the file exists.
    """

    file_path = validate_document_source(source)

    chunk_ids = get_source_chunk_ids(source)

    if not chunk_ids:
        raise SourceNotFoundError(
            "Document source was not found."
        )

    file_exists = file_path.exists()

    if file_exists and not file_path.is_file():
        raise SourceValidationError(
            "Document path is not a regular file."
        )

    temporary_path = None

    # Stage the file before deleting vectors.
    if file_exists:

        temporary_path = file_path.with_name(
            f".pending-delete-{uuid4().hex}"
        )

        file_path.rename(temporary_path)

    try:

        deleted_chunks = delete_source_chunks(source)

    except Exception:

        # Attempt to restore the original file.
        if (
            temporary_path is not None
            and temporary_path.exists()
            and not file_path.exists()
        ):
            temporary_path.rename(file_path)

        raise

    file_deleted = False
    cleanup_pending = False

    # Remove the staged file after vector deletion.
    if temporary_path is not None:

        try:
            temporary_path.unlink()
            file_deleted = True

        except OSError:
            cleanup_pending = True

    status = (
        "partial_success"
        if cleanup_pending
        else "success"
    )

    message = (
        "Document vectors removed, but file cleanup is pending."
        if cleanup_pending
        else "Document deleted successfully."
    )

    return {
        "source": source,
        "source_type": "document",
        "deleted_chunks": deleted_chunks,
        "file_existed": file_exists,
        "file_deleted": file_deleted,
        "cleanup_pending": cleanup_pending,
        "remaining_chunks": get_chunk_count(),
        "status": status,
        "message": message
    }


def validate_website_source(source: str) -> str:
    """
    Validate the format of a stored website source.

    This function does not access the internet,
    perform DNS resolution or fetch the website.
    """

    if not source or not source.strip():
        raise SourceValidationError(
            "Website source cannot be empty."
        )

    if len(source) > 2048:
        raise SourceValidationError(
            "Website URL is too long."
        )

    if source != source.strip():
        raise SourceValidationError(
            "Invalid website URL."
        )

    if any(
        char.isspace()
        or ord(char) < 32
        or ord(char) == 127
        or char == "\\"
        for char in source
    ):
        raise SourceValidationError(
            "Invalid characters in website URL."
        )

    try:

        parsed = urlsplit(source)

        if parsed.scheme.lower() not in (
            "http", "https"
        ):
            raise SourceValidationError(
                "Only HTTP and HTTPS websites are allowed."
            )

        if not parsed.hostname:
            raise SourceValidationError(
                "Website hostname is missing."
            )

        if (
            parsed.username is not None
            or parsed.password is not None
        ):
            raise SourceValidationError(
                "Website credentials are not allowed."
            )

        # Accessing port also validates its format.
        port = parsed.port

        if parsed.fragment:
            raise SourceValidationError(
                "Website fragments are not allowed."
            )

    except SourceValidationError:
        raise

    except ValueError as exc:

        raise SourceValidationError(
            "Invalid website URL."
        ) from exc

    # Preserve the exact stored source identity.
    return source


def delete_website(source: str) -> dict:
    """
    Remove all indexed chunks belonging
    to an exact website source.
    """

    source = validate_website_source(source)

    chunk_ids = get_source_chunk_ids(source)

    if not chunk_ids:
        raise SourceNotFoundError(
            "Website source was not found."
        )

    deleted_chunks = delete_source_chunks(source)

    return {
        "source": source,
        "source_type": "website",
        "deleted_chunks": deleted_chunks,
        "remaining_chunks": get_chunk_count(),
        "status": "success",
        "message": "Website deleted successfully."
    }
