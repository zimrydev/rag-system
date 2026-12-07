
from unittest.mock import patch

import chromadb
import requests

from fastapi.testclient import TestClient

from main import app
from services import vector_store as vs


SOURCE = "https://rag-test.invalid/neptune"


def fake_embeddings(texts):

    return [
        [1.0, 0.0, 0.0]
        for _ in texts
    ]


def main():

    db = chromadb.EphemeralClient()

    collection = db.create_collection(
        name="website_reindex_test"
    )

    collection.add(
        ids=["old-website-id", "protected-id"],
        documents=[
            "Neptune Web rental: Rs. 2500. Code: WEB-OLD-1234.",
            "Protected document content."
        ],
        embeddings=[
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0]
        ],
        metadatas=[
            {
                "source": SOURCE,
                "page": 1,
                "chunk_index": 0
            },
            {
                "source": "protected.txt",
                "page": 1,
                "chunk_index": 0
            }
        ]
    )

    updated_documents = [
        {
            "text": (
                "Neptune Web rental: Rs. 3900. "
                "Code: WEB-NEW-5678."
            ),
            "source": SOURCE,
            "page": 1
        }
    ]

    with patch.object(
        vs, "get_collection",
        return_value=collection
    ), patch.object(
        vs, "generate_embeddings",
        side_effect=fake_embeddings
    ), patch(
        "services.replacement_service.validate_url",
        side_effect=lambda url: url
    ), patch(
        "services.knowledge_service.get_collection",
        return_value=collection
    ):

        with TestClient(app) as client:

            endpoint = "/api/sources/website/reindex"

            print("TEST 1: Successful website re-indexing")

            with patch(
                "services.replacement_service.load_website",
                return_value=updated_documents
            ):

                response = client.post(
                    endpoint,
                    json={"url": SOURCE}
                )

            assert response.status_code == 200, response.text

            result = response.json()

            assert result["previous_chunks"] == 1
            assert result["new_chunks"] == 1
            assert result["removed_stale_chunks"] == 1

            current = vs.snapshot_source_records(SOURCE)

            assert "WEB-NEW-5678" in current["documents"][0]
            assert "WEB-OLD-1234" not in current["documents"][0]
            assert "old-website-id" not in current["ids"]

            print("PASSED")

            print("TEST 2: Identical website re-indexing")

            before = vs.snapshot_source_records(SOURCE)

            with patch(
                "services.replacement_service.load_website",
                return_value=updated_documents
            ):

                response = client.post(
                    endpoint,
                    json={"url": SOURCE}
                )

            assert response.status_code == 200
            assert response.json()["removed_stale_chunks"] == 0
            assert vs.snapshot_source_records(SOURCE) == before

            print("PASSED")

            print("TEST 3: Website timeout protection")

            before = vs.snapshot_source_records(SOURCE)

            with patch(
                "services.replacement_service.load_website",
                side_effect=requests.exceptions.Timeout(
                    "Simulated timeout"
                )
            ):

                response = client.post(
                    endpoint,
                    json={"url": SOURCE}
                )

            assert response.status_code == 504
            assert vs.snapshot_source_records(SOURCE) == before

            print("PASSED")

            print("TEST 4: Website connection failure")

            with patch(
                "services.replacement_service.load_website",
                side_effect=requests.exceptions.ConnectionError(
                    "Simulated connection failure"
                )
            ):

                response = client.post(
                    endpoint,
                    json={"url": SOURCE}
                )

            assert response.status_code == 502
            assert vs.snapshot_source_records(SOURCE) == before

            print("PASSED")

            print("TEST 5: Empty website content")

            with patch(
                "services.replacement_service.load_website",
                return_value=[]
            ):

                response = client.post(
                    endpoint,
                    json={"url": SOURCE}
                )

            assert response.status_code == 400
            assert vs.snapshot_source_records(SOURCE) == before

            print("PASSED")

            print("TEST 6: Nonexistent website")

            response = client.post(
                endpoint,
                json={
                    "url": "https://missing.invalid/"
                }
            )

            assert response.status_code == 404

            print("PASSED")

            print("TEST 7: Invalid website source")

            response = client.post(
                endpoint,
                json={"url": "sample.txt"}
            )

            assert response.status_code == 400

            print("PASSED")

            print("TEST 8: Unrelated knowledge preservation")

            protected = collection.get(
                ids=["protected-id"],
                include=["documents"]
            )

            assert protected["documents"] == [
                "Protected document content."
            ]

            assert collection.count() == 2

            inventory = client.get("/api/sources").json()

            assert inventory["total_sources"] == 2
            assert inventory["total_websites"] == 1
            assert inventory["total_documents"] == 1

            print("PASSED")

    db.delete_collection(
        name="website_reindex_test"
    )

    print("=" * 60)
    print("WEBSITE RE-INDEXING TEST SUMMARY")
    print("Tests passed: 8/8")
    print("All website re-indexing checks passed.")


if __name__ == "__main__":
    main()
