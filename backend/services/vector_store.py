
import hashlib
from pathlib import Path

import chromadb

from services.embeddings import (
    generate_embeddings,
    generate_query_embedding
)


BASE_DIR = Path(__file__).resolve().parents[1]

DB_PATH = BASE_DIR / "chroma_db"

COLLECTION_NAME = "rag_documents"

_client = None


def get_collection():

    global _client

    if _client is None:
        _client = chromadb.PersistentClient(
            path=str(DB_PATH)
        )

    collection = _client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    return collection


def add_chunks(chunks: list[dict]) -> int:

    if not chunks:
        return 0

    collection = get_collection()

    texts = [chunk["text"] for chunk in chunks]

    embeddings = generate_embeddings(texts)

    ids = []
    metadatas = []

    for chunk in chunks:

        unique_text = (
            f'{chunk["source"]}-'
            f'{chunk["page"]}-'
            f'{chunk["chunk_index"]}-'
            f'{chunk["text"]}'
        )

        chunk_id = hashlib.sha256(
            unique_text.encode("utf-8")
        ).hexdigest()

        ids.append(chunk_id)

        metadatas.append({
            "source": chunk["source"],
            "page": chunk["page"],
            "chunk_index": chunk["chunk_index"]
        })

    collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(chunks)


def search_chunks(
    query: str,
    top_k: int = 3
) -> list[dict]:

    if not query.strip():
        raise ValueError("Query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    collection = get_collection()

    total_chunks = collection.count()

    if total_chunks == 0:
        return []

    query_embedding = generate_query_embedding(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, total_chunks),
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    retrieved_chunks = []

    for text, metadata, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):

        retrieved_chunks.append({
            "text": text,
            "source": metadata["source"],
            "page": metadata["page"],
            "chunk_index": metadata["chunk_index"],
            "distance": float(distance)
        })

    return retrieved_chunks


def get_chunk_count() -> int:

    return get_collection().count()

#prevent duplicate website ingestion.
def source_exists(source: str) -> bool:

    collection = get_collection()

    results = collection.get(
        where={"source": source},
        limit=1,
        include=["metadatas"]
    )

    return bool(results["ids"])

#deletion function

def get_source_chunk_ids(source: str) -> list[str]:
    """
    Return the IDs of all chunks belonging
    to an exact source.
    """

    if not source.strip():
        raise ValueError("Source cannot be empty.")

    collection = get_collection()

    results = collection.get(
        where={"source": source},
        include=["metadatas"]
    )

    return results["ids"]


def delete_source_chunks(source: str) -> int:
    """
    Delete all chunks belonging to an exact source.

    Returns the number of matching chunks removed.
    """

    collection = get_collection()

    chunk_ids = get_source_chunk_ids(source)

    if not chunk_ids:
        return 0

    collection.delete(ids=chunk_ids)

    remaining_ids = get_source_chunk_ids(source)

    if remaining_ids:
        raise RuntimeError(
            "Some source chunks could not be deleted."
        )

    return len(chunk_ids)
