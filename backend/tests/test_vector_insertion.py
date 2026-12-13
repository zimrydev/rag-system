
from unittest.mock import patch

import chromadb

from services import vector_store as vs


def main():
    db = chromadb.EphemeralClient()

    collection = db.create_collection(
        name="vector_insertion_test"
    )

    chunks = [
        {
            "source": "insertion_test.txt",
            "page": 1,
            "chunk_index": 0,
            "text": "Monthly rental: Rs. 4500."
        },
        {
            "source": "insertion_test.txt",
            "page": 1,
            "chunk_index": 1,
            "text": "Support code: TEST-1234."
        }
    ]

    try:
        with patch.object(
            vs,
            "get_collection",
            return_value=collection
        ), patch.object(
            vs,
            "generate_embeddings",
            return_value=[
                [1.0, 0.0, 0.0],
                [0.0, 1.0, 0.0]
            ]
        ):
            print("TEST 1: Embedding insertion")

            vs.add_chunks(chunks)

            assert collection.count() == 2

            print("PASSED")

            print("TEST 2: Duplicate prevention")

            vs.add_chunks(chunks)

            assert collection.count() == 2

            print("PASSED")

            print("TEST 3: Snapshot verification")

            snapshot = vs.snapshot_source_records(
                "insertion_test.txt"
            )

            assert len(snapshot["ids"]) == 2
            assert len(snapshot["documents"]) == 2
            assert len(snapshot["embeddings"]) == 2
            assert len(snapshot["metadatas"]) == 2

            print("PASSED")

            print("TEST 4: Indexed records retrieval")

            records = vs.get_indexed_chunks()

            assert len(records) == 2

            assert all(
                record["source"] == "insertion_test.txt"
                for record in records
            )

            print("PASSED")

    finally:
        db.delete_collection(
            name="vector_insertion_test"
        )

    print("=" * 60)
    print("VECTOR INSERTION TEST SUMMARY")
    print("Tests passed: 4/4")
    print("All vector insertion checks passed.")


if __name__ == "__main__":
    main()
