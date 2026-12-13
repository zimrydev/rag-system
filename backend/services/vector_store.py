
import hashlib
from pathlib import Path

import chromadb
import numpy as np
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
        embeddings=np.asarray(embeddings, dtype=np.float32),
        metadatas=metadatas
    )

    return len(chunks)



def search_chunks(
    query: str,
    top_k: int = 3,
    where: dict | None = None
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

    query_options = {
        "query_embeddings": [query_embedding],
        "n_results": min(top_k, total_chunks),
        "include": [
            "documents",
            "metadatas",
            "distances"
        ]
    }

    if where is not None:
        query_options["where"] = where

    results = collection.query(**query_options)

    documents = results["documents"]
    metadatas = results["metadatas"]
    distances = results["distances"]

    if (
        documents is None
        or metadatas is None
        or distances is None
    ):
        raise RuntimeError(
            "ChromaDB returned incomplete query results."
        )

    if not documents or not metadatas or not distances:
        return []

    if not (
        len(documents[0])
        == len(metadatas[0])
        == len(distances[0])
    ):
        raise RuntimeError(
            "ChromaDB query result lengths do not match."
        )

    retrieved_chunks = []

    for text, metadata, distance in zip(
        documents[0],
        metadatas[0],
        distances[0]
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


def prepare_source_records(
    source: str,
    chunks: list[dict]
) -> dict:
    """
    Prepare replacement records without changing ChromaDB.
    """

    if not source.strip():
        raise ValueError("Source cannot be empty.")

    if not chunks:
        raise ValueError("No replacement chunks were generated.")

    ids = []
    texts = []
    metadatas = []

    for chunk in chunks:

        text = chunk["text"]

        if not text.strip():
            raise ValueError("Replacement chunk cannot be empty.")

        unique_text = (
            f'{source}-'
            f'{chunk["page"]}-'
            f'{chunk["chunk_index"]}-'
            f'{text}'
        )

        chunk_id = hashlib.sha256(
            unique_text.encode("utf-8")
        ).hexdigest()

        ids.append(chunk_id)
        texts.append(text)

        metadatas.append({
            "source": source,
            "page": chunk["page"],
            "chunk_index": chunk["chunk_index"]
        })

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate replacement chunk IDs.")

    embeddings = generate_embeddings(texts)

    return {
        "ids": ids,
        "documents": texts,
        "embeddings": embeddings,
        "metadatas": metadatas
    }


def snapshot_source_records(source: str) -> dict:
    """
    Capture existing source records for recovery.
    """

    collection = get_collection()

    results = collection.get(
        where={"source": source},
        include=[
            "documents",
            "embeddings",
            "metadatas"
        ]
    )

    embeddings = results["embeddings"]

    if isinstance(embeddings, np.ndarray):
        embeddings = embeddings.tolist()

    return {
        "ids": list(results["ids"]),
        "documents": results["documents"],
        "embeddings": embeddings,
        "metadatas": results["metadatas"]
    }


def restore_source_records(
    source: str,
    snapshot: dict
) -> None:
    """
    Attempt to restore a source to its previous state.
    """

    collection = get_collection()

    if snapshot["ids"]:

        collection.upsert(
            ids=snapshot["ids"],
            documents=snapshot["documents"],
            embeddings=snapshot["embeddings"],
            metadatas=snapshot["metadatas"]
        )

    current_ids = set(get_source_chunk_ids(source))
    original_ids = set(snapshot["ids"])

    extra_ids = current_ids - original_ids

    if extra_ids:

        collection.delete(
            ids=list(extra_ids)
        )

    restored_ids = set(get_source_chunk_ids(source))

    if restored_ids != original_ids:

        raise RuntimeError(
            "Source recovery could not be verified."
        )


def replace_source_records(
    source: str,
    prepared: dict,
    snapshot: dict
) -> dict:
    """
    Store prepared replacement records and remove stale IDs.

    Attempt recovery if replacement fails.
    """

    collection = get_collection()

    old_ids = set(snapshot["ids"])
    new_ids = set(prepared["ids"])

    if not old_ids:
        raise ValueError("Original source does not exist.")

    if not new_ids:
        raise ValueError("Replacement records cannot be empty.")

    if any(
        metadata["source"] != source
        for metadata in prepared["metadatas"]
    ):
        raise ValueError("Replacement source mismatch.")

    if set(get_source_chunk_ids(source)) != old_ids:
        raise RuntimeError(
            "Source changed during replacement preparation."
        )

    stale_ids = old_ids - new_ids

    try:

        # Store updated knowledge first.
        collection.upsert(
            ids=prepared["ids"],
            documents=prepared["documents"],
            embeddings=prepared["embeddings"],
            metadatas=prepared["metadatas"]
        )

        # Remove only outdated records.
        if stale_ids:

            collection.delete(
                ids=list(stale_ids)
            )

        actual_ids = set(
            get_source_chunk_ids(source)
        )

        if actual_ids != new_ids:

            raise RuntimeError(
                "Replacement verification failed."
            )

    except Exception:

        restore_source_records(
            source,
            snapshot
        )

        raise

    return {
        "previous_chunks": len(old_ids),
        "new_chunks": len(new_ids),
        "removed_stale_chunks": len(stale_ids),
        "remaining_chunks": get_chunk_count()
    }

def get_indexed_chunks() -> list[dict]:
    """
    Read indexed text and metadata without
    loading stored embedding vectors.
    """

    collection = get_collection()

    results = collection.get(
        include=["documents", "metadatas"]
    )

    documents = results["documents"]
    metadatas = results["metadatas"]

    if documents is None or metadatas is None:
        raise RuntimeError(
            "ChromaDB returned incomplete indexed records."
        )

    if len(documents) != len(metadatas):
        raise RuntimeError(
            "Indexed document and metadata counts do not match."
        )

    chunks = []

    for text, metadata in zip(documents, metadatas):
        chunks.append({
            "text": text,
            "source": metadata["source"],
            "page": metadata["page"],
            "chunk_index": metadata["chunk_index"]
        })

    return chunks
