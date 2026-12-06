
from services.website_loader import (
    load_website,
    validate_url
)

from services.chunking import chunk_documents

from services.vector_store import (
    add_chunks,
    source_exists
)


class DuplicateWebsiteError(ValueError):
    pass


def ingest_website(url: str) -> dict:

    url = validate_url(url)

    if source_exists(url):
        raise DuplicateWebsiteError(
            "This website has already been indexed."
        )

    documents = load_website(url)

    chunks = chunk_documents(documents)

    if not chunks:
        raise ValueError(
            "No website chunks were generated."
        )

    processed = add_chunks(chunks)

    return {
        "url": url,
        "pages_processed": len(documents),
        "chunks_generated": len(chunks),
        "chunks_processed": processed,
        "status": "success",
        "message": (
            "Website indexed successfully."
        )
    }
