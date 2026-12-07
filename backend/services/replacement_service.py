
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from services.document_loader import load_document
from services.chunking import chunk_documents

from services.upload_service import (
    validate_filename,
    MAX_FILE_SIZE,
    READ_SIZE,
    UploadValidationError,
    FileTooLargeError
)

from services.deletion_service import (
    validate_document_source,
    validate_website_source,
    SourceNotFoundError,
    SourceValidationError
)

from services.vector_store import (
    get_source_chunk_ids,
    prepare_source_records,
    snapshot_source_records,
    replace_source_records,
    restore_source_records
)

from services.website_loader import (
    load_website,
    validate_url
)


logger = logging.getLogger(__name__)


def save_replacement_file(
    file: UploadFile,
    destination: Path
) -> int:

    total_size = 0

    with destination.open("xb") as output:

        while True:

            data = file.file.read(READ_SIZE)

            if not data:
                break

            total_size += len(data)

            if total_size > MAX_FILE_SIZE:

                raise FileTooLargeError(
                    "Maximum file size is 10 MB."
                )

            output.write(data)

    if total_size == 0:

        raise UploadValidationError(
            "The replacement file is empty."
        )

    return total_size


def replace_document(
    source: str,
    file: UploadFile
) -> dict:

    file_path = validate_document_source(source)

    filename = validate_filename(
        file.filename or ""
    )

    if filename != source:

        raise UploadValidationError(
            "Replacement filename must match "
            "the original document filename."
        )

    if not get_source_chunk_ids(source):

        raise SourceNotFoundError(
            "Document source was not found."
        )

    if file_path.exists() and not file_path.is_file():

        raise SourceValidationError(
            "Document path is not a regular file."
        )

    # Protect against Windows filename aliases.
    if file_path.exists() and file_path.name != source:

        raise SourceValidationError(
            "Document filename does not match."
        )

    token = uuid4().hex

    staging_path = file_path.with_name(
        f".replacement-{token}{file_path.suffix}"
    )

    backup_path = file_path.with_name(
        f".backup-{token}{file_path.suffix}"
    )

    original_moved = False
    replacement_installed = False
    vector_replacement_started = False
    snapshot = None

    try:

        # Step 1: Save replacement temporarily.
        total_size = save_replacement_file(
            file,
            staging_path
        )

        # Step 2: Extract replacement content.
        documents = load_document(
            str(staging_path)
        )

        if not documents:

            raise UploadValidationError(
                "No readable text found."
            )

        # Preserve the original source identity.
        for document in documents:

            document["source"] = source

        chunks = chunk_documents(
            documents,
            chunk_size=500,
            chunk_overlap=100
        )

        if not chunks:

            raise UploadValidationError(
                "No replacement chunks were generated."
            )

        # Step 3: Prepare embeddings before mutation.
        prepared = prepare_source_records(
            source,
            chunks
        )

        # Step 4: Snapshot original vectors.
        snapshot = snapshot_source_records(
            source
        )

        if not snapshot["ids"]:

            raise SourceNotFoundError(
                "Document source was not found."
            )

        # Step 5: Preserve original uploaded file.
        if file_path.exists():

            file_path.rename(backup_path)

            original_moved = True

        # Step 6: Install replacement file.
        staging_path.rename(file_path)

        replacement_installed = True

        # Step 7: Replace indexed knowledge.
        vector_replacement_started = True

        result = replace_source_records(
            source,
            prepared,
            snapshot
        )

    except Exception:

        # Attempt vector and file recovery independently.
        recovery_errors = []

        if (
            vector_replacement_started
            and snapshot is not None
        ):

            try:

                restore_source_records(
                    source,
                    snapshot
                )

            except Exception as error:

                recovery_errors.append(error)

                logger.exception(
                    "Vector recovery failed."
                )

        try:

            if replacement_installed:

                file_path.unlink(
                    missing_ok=True
                )

            if original_moved:

                backup_path.rename(file_path)

        except Exception as error:

            recovery_errors.append(error)

            logger.exception(
                "Original file recovery failed."
            )

        if recovery_errors:

            raise RuntimeError(
                "Replacement recovery failed. "
                "Inspect the database and backup files."
            ) from recovery_errors[0]

        raise

    finally:

        try:

            staging_path.unlink(
                missing_ok=True
            )

        except OSError:

            logger.exception(
                "Temporary replacement cleanup failed."
            )

    # Replacement succeeded. Remove the old file backup.
    cleanup_pending = False

    if original_moved:

        try:

            backup_path.unlink(
                missing_ok=True
            )

        except OSError:

            cleanup_pending = True

            logger.exception(
                "Old file backup cleanup failed."
            )

    return {
        "source": source,
        "source_type": "document",
        **result,
        "file_size_bytes": total_size,
        "cleanup_pending": cleanup_pending,
        "status": (
            "partial_success"
            if cleanup_pending
            else "success"
        ),
        "message": (
            "Document replaced, but backup cleanup is pending."
            if cleanup_pending
            else "Document replaced successfully."
        )
    }


def reindex_website(source: str) -> dict:

    source = validate_website_source(source)

    if not get_source_chunk_ids(source):

        raise SourceNotFoundError(
            "Website source was not found."
        )

    # Unlike deletion, refreshing requires safe
    # access to the external website.
    validated_url = validate_url(source)

    if validated_url != source:

        raise SourceValidationError(
            "Website URL does not match "
            "the indexed source."
        )

    # Fetch new content before changing old knowledge.
    documents = load_website(validated_url)

    if not documents:

        raise ValueError(
            "No readable website content found."
        )

    for document in documents:

        document["source"] = source

    chunks = chunk_documents(
        documents,
        chunk_size=500,
        chunk_overlap=100
    )

    if not chunks:

        raise ValueError(
            "No replacement website chunks were generated."
        )

    prepared = prepare_source_records(
        source,
        chunks
    )

    snapshot = snapshot_source_records(
        source
    )

    if not snapshot["ids"]:

        raise SourceNotFoundError(
            "Website source was not found."
        )

    result = replace_source_records(
        source,
        prepared,
        snapshot
    )

    return {
        "source": source,
        "source_type": "website",
        **result,
        "status": "success",
        "message": "Website re-indexed successfully."
    }
