
from unittest.mock import patch

import chromadb

from services import vector_store as vs


SOURCE = "replacement_test.txt"


def make_chunks(texts):

    return [
        {
            "source": SOURCE,
            "page": 1,
            "chunk_index": index,
            "text": text
        }
        for index, text in enumerate(texts)
    ]


def fake_embeddings(texts):

    return [
        [1.0, 0.0, 0.0]
        for _ in texts
    ]


def read_source():

    return vs.snapshot_source_records(SOURCE)


def main():

    db = chromadb.EphemeralClient()

    collection = db.create_collection(
        name="vector_replacement_test"
    )

    with patch.object(
        vs,
        "get_collection",
        return_value=collection
    ), patch.object(
        vs,
        "generate_embeddings",
        side_effect=fake_embeddings
    ):

        # Seed original records.
        original = vs.prepare_source_records(
            SOURCE,
            make_chunks([
                "Original monthly rental: 2500.",
                "Original support code: OLD-1234."
            ])
        )

        collection.upsert(**original)

        # Add an unrelated protected record.
        collection.add(
            ids=["protected-id"],
            documents=["Unrelated knowledge."],
            embeddings=[[0.0, 1.0, 0.0]],
            metadatas=[{
                "source": "protected.txt",
                "page": 1,
                "chunk_index": 0
            }]
        )

        # Test 1: Replace two chunks with one.
        print("TEST 1: Successful replacement")

        prepared = vs.prepare_source_records(
            SOURCE,
            make_chunks([
                "Updated monthly rental: 3900."
            ])
        )

        result = vs.replace_source_records(
            SOURCE,
            prepared,
            read_source()
        )

        assert result["previous_chunks"] == 2
        assert result["new_chunks"] == 1
        assert result["removed_stale_chunks"] == 2

        assert read_source()["documents"] == [
            "Updated monthly rental: 3900."
        ]

        assert collection.count() == 2

        print("PASSED")

        # Test 2: Identical replacement.
        print("TEST 2: Identical replacement")

        before = read_source()

        result = vs.replace_source_records(
            SOURCE,
            prepared,
            before
        )

        assert result["removed_stale_chunks"] == 0
        assert read_source() == before

        print("PASSED")

        # Test 3: Embedding failure.
        print("TEST 3: Embedding failure")

        before = read_source()

        with patch.object(
            vs,
            "generate_embeddings",
            side_effect=RuntimeError(
                "Simulated embedding failure"
            )
        ):

            try:

                vs.prepare_source_records(
                    SOURCE,
                    make_chunks(["Invalid replacement"])
                )

            except RuntimeError:

                pass

            else:

                raise AssertionError(
                    "Expected embedding failure."
                )

        assert read_source() == before

        print("PASSED")

        # Test 4: Database failure after new upsert.
        print("TEST 4: Database failure recovery")

        before = read_source()

        prepared = vs.prepare_source_records(
            SOURCE,
            make_chunks([
                "Replacement that should fail."
            ])
        )

        real_delete = collection.delete

        attempts = 0

        def fail_once(*args, **kwargs):

            nonlocal attempts

            attempts += 1

            if attempts == 1:

                raise RuntimeError(
                    "Simulated database deletion failure"
                )

            return real_delete(*args, **kwargs)

        with patch.object(
            collection,
            "delete",
            side_effect=fail_once
        ):

            try:

                vs.replace_source_records(
                    SOURCE,
                    prepared,
                    before
                )

            except RuntimeError:

                pass

            else:

                raise AssertionError(
                    "Expected database failure."
                )

        assert read_source() == before

        print("PASSED")

        # Test 5: Unrelated knowledge preservation.
        print("TEST 5: Unrelated source preservation")

        protected = collection.get(
            ids=["protected-id"],
            include=["documents"]
        )

        assert protected["ids"] == ["protected-id"]

        assert protected["documents"] == [
            "Unrelated knowledge."
        ]

        assert collection.count() == 2

        print("PASSED")

    db.delete_collection(
        name="vector_replacement_test"
    )

    print("=" * 60)
    print("VECTOR REPLACEMENT TEST SUMMARY")
    print("Tests passed: 5/5")
    print("All vector replacement checks passed.")


if __name__ == "__main__":
    main()
