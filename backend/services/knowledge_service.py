
from pathlib import Path
from urllib.parse import urlparse

from services.vector_store import get_collection


def get_source_type(source: str) -> str:
    """
    Identify whether a source is a website
    or a supported document format.
    """

    parsed_url = urlparse(source)

    if parsed_url.scheme.lower() in ("http", "https"):
        return "website"

    extension = Path(source).suffix.lower()

    supported_types = {
        ".pdf": "pdf",
        ".txt": "txt",
        ".docx": "docx",
        ".csv": "csv"
    }

    return supported_types.get(extension, "unknown")


def list_knowledge_sources() -> list[dict]:
    """
    Group indexed chunks by their original source.
    """

    collection = get_collection()

    results = collection.get(
        include=["metadatas"]
    )

    metadatas = results.get("metadatas") or []

    sources = {}

    for metadata in metadatas:

        if not metadata:
            continue

        source = metadata.get("source")

        if not isinstance(source, str) or not source.strip():
            continue

        if source not in sources:

            sources[source] = {
                "source": source,
                "source_type": get_source_type(source),
                "chunk_count": 0
            }

        sources[source]["chunk_count"] += 1

    return sorted(
        sources.values(),
        key=lambda item: item["source"].lower()
    )


def get_knowledge_summary() -> dict:
    """
    Return knowledge base statistics.
    """

    sources = list_knowledge_sources()

    total_documents = sum(
        1
        for source in sources
        if source["source_type"] in (
            "pdf", "txt", "docx", "csv"
        )
    )

    total_websites = sum(
        1
        for source in sources
        if source["source_type"] == "website"
    )

    total_unknown_sources = sum(
        1
        for source in sources
        if source["source_type"] == "unknown"
    )

    total_chunks = get_collection().count()

    grouped_chunks = sum(
        source["chunk_count"]
        for source in sources
    )

    return {
        "total_sources": len(sources),
        "total_documents": total_documents,
        "total_websites": total_websites,
        "total_unknown_sources": total_unknown_sources,
        "total_chunks": total_chunks,
        "ungrouped_chunks": total_chunks - grouped_chunks,
        "sources": sources
    }
