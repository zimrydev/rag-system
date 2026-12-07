
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import chromadb

from fastapi.testclient import TestClient

from main import app
from services import vector_store


TEST_URL = "https://rag-test.invalid/saturn"
OTHER_URL = "https://rag-test.invalid/other"


def seed_test_collection(collection):

    collection.add(
        ids=[
            "website-chunk-1",
            "website-chunk-2",
            "other-website-chunk",
            "document-chunk"
        ],
        documents=[
            "Saturn package monthly data: 90 GB.",
            "Saturn support code: WEB-DELETE-5839.",
            "Another website's information.",
            "An unrelated document."
        ],
        embeddings=[
            [1.0, 0.0, 0.0],
            [0.9, 0.1, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0]
        ],
        metadatas=[
            {
                "source": TEST_URL,
                "page": 1,
                "chunk_index": 0
            },
            {
                "source": TEST_URL,
                "page": 1,
                "chunk_index": 1
            },
            {
                "source": OTHER_URL,
                "page": 1,
                "chunk_index": 0
            },
            {
                "source": "protected_document.txt",
                "page": 1,
                "chunk_index": 0
            }
        ]
    )


def test_website_lifecycle(client, collection):

    print("=" * 60)
    print("WEBSITE DELETION LIFECYCLE TEST")

    before = client.get("/api/sources").json()

    assert before["total_sources"] == 3
    assert before["total_websites"] == 2
    assert before["total_chunks"] == 4

    print("Original sources:", before["total_sources"])
    print("Original chunks:", before["total_chunks"])

    response = client.delete(
        "/api/sources/website",
        params={"source": TEST_URL}
    )

    assert response.status_code == 200

    result = response.json()

    assert result["source"] == TEST_URL
    assert result["source_type"] == "website"
    assert result["status"] == "success"
    assert result["deleted_chunks"] == 2
    assert result["remaining_chunks"] == 2

    print("Website deletion: PASSED")
    print("Deleted chunks:", result["deleted_chunks"])

    remaining = collection.get(
        include=["documents", "metadatas"]
    )

    assert set(remaining["ids"]) == {
        "other-website-chunk",
        "document-chunk"
    }

    assert collection.count() == 2

    print("Unrelated chunks preserved: PASSED")

    after = client.get("/api/sources").json()

    assert after["total_sources"] == 2
    assert after["total_websites"] == 1
    assert after["total_documents"] == 1
    assert after["total_chunks"] == 2

    print("Updated inventory: PASSED")

    response = client.delete(
        "/api/sources/website",
        params={"source": TEST_URL}
    )

    assert response.status_code == 404

    print("Repeated deletion: PASSED")


def test_invalid_sources(client):

    print("\n" + "=" * 60)
    print("WEBSITE DELETION VALIDATION TEST")

    before = client.get("/api/sources").json()

    test_cases = [
        ("https://missing.invalid/", 404),
        ("sample.txt", 400),
        ("ftp://example.com/", 400),
        ("file:///C:/Windows/test.txt", 400),
        ("https://", 400),
        ("https://user:pass@example.com/", 400),
        ("https://example.com/#section", 400),
        ("https://example.com:abc/", 400),
        ("", 422)
    ]

    for source, expected_status in test_cases:

        response = client.delete(
            "/api/sources/website",
            params={"source": source}
        )

        print(
            f"Source: {source!r} | "
            f"Expected: {expected_status} | "
            f"Received: {response.status_code}"
        )

        assert response.status_code == expected_status

        print("Status: PASSED")

    assert client.get("/api/sources").json() == before

    print("Invalid requests did not change inventory.")


def main():

    with TemporaryDirectory() as temp_dir:

        # Ephemeral client keeps the test database
        # separate from the production collection.
        db = chromadb.EphemeralClient()

        collection = db.create_collection(
            name="website_deletion_test"
        )

        seed_test_collection(collection)

        with patch.object(
            vector_store,
            "get_collection",
            return_value=collection
        ):

            # knowledge_service imports get_collection
            # directly, so patch that reference as well.
            with patch(
                "services.knowledge_service.get_collection",
                return_value=collection
            ):

                with TestClient(app) as client:

                    # Fail if deletion attempts DNS resolution.
                    with patch(
                        "socket.getaddrinfo",
                        side_effect=AssertionError(
                            "Unexpected DNS lookup"
                        )
                    ):

                        test_website_lifecycle(
                            client,
                            collection
                        )

                        test_invalid_sources(client)

        db.delete_collection(
            name="website_deletion_test"
        )

    print("\n" + "=" * 60)
    print("WEBSITE DELETION TEST SUMMARY")
    print("Test groups passed: 2/2")
    print("DNS-independent deletion: PASSED")
    print("Isolated database testing: PASSED")
    print("All website deletion checks passed.")


if __name__ == "__main__":
    main()
