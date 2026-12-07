
import time

import requests


BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 15


def get_stats():

    response = requests.get(
        f"{BASE_URL}/api/stats",
        timeout=TIMEOUT
    )

    response.raise_for_status()

    return response.json()["stored_chunks"]


def test_sources_endpoint():

    print("=" * 60)
    print("KNOWLEDGE SOURCES API TEST")

    start_time = time.perf_counter()

    response = requests.get(
        f"{BASE_URL}/api/sources",
        timeout=TIMEOUT
    )

    elapsed = time.perf_counter() - start_time

    print("HTTP status:", response.status_code)

    assert response.status_code == 200

    assert "application/json" in (
        response.headers.get("Content-Type", "")
    )

    data = response.json()

    print("Response format: JSON")
    print(f"Response time: {elapsed:.4f} seconds")

    print("Status: PASSED")

    return data


def test_response_structure(data):

    print("\n" + "=" * 60)
    print("RESPONSE STRUCTURE TEST")

    required_fields = [
        "total_sources",
        "total_documents",
        "total_websites",
        "total_unknown_sources",
        "total_chunks",
        "ungrouped_chunks",
        "sources"
    ]

    for field in required_fields:

        assert field in data, (
            f"Missing response field: {field}"
        )

        print(f"{field}: PASSED")

    for field in required_fields[:-1]:

        assert type(data[field]) is int
        assert data[field] >= 0

    assert isinstance(data["sources"], list)

    print("Response structure: PASSED")


def test_source_records(data):

    print("\n" + "=" * 60)
    print("SOURCE RECORD VALIDATION")

    sources = data["sources"]

    valid_types = {
        "pdf",
        "txt",
        "docx",
        "csv",
        "website",
        "unknown"
    }

    source_names = []

    for source in sources:

        assert isinstance(source["source"], str)
        assert source["source"].strip()

        assert source["source_type"] in valid_types

        assert type(source["chunk_count"]) is int
        assert source["chunk_count"] > 0

        source_names.append(source["source"])

        print(
            f"{source['source']} | "
            f"{source['source_type']} | "
            f"{source['chunk_count']} chunks"
        )

    assert len(source_names) == len(set(source_names))

    print("Unique sources:", len(source_names))
    print("Source record validation: PASSED")


def test_summary_consistency(data):

    print("\n" + "=" * 60)
    print("SUMMARY CONSISTENCY TEST")

    sources = data["sources"]

    document_count = sum(
        1
        for source in sources
        if source["source_type"] in (
            "pdf", "txt", "docx", "csv"
        )
    )

    website_count = sum(
        1
        for source in sources
        if source["source_type"] == "website"
    )

    unknown_count = sum(
        1
        for source in sources
        if source["source_type"] == "unknown"
    )

    grouped_chunks = sum(
        source["chunk_count"]
        for source in sources
    )

    assert data["total_sources"] == len(sources)

    assert data["total_documents"] == document_count

    assert data["total_websites"] == website_count

    assert data["total_unknown_sources"] == unknown_count

    assert (
        grouped_chunks + data["ungrouped_chunks"]
        == data["total_chunks"]
    )

    assert data["total_chunks"] == get_stats()

    print("Total sources:", data["total_sources"])
    print("Documents:", document_count)
    print("Websites:", website_count)
    print("Unknown sources:", unknown_count)
    print("Grouped chunks:", grouped_chunks)
    print("Ungrouped chunks:", data["ungrouped_chunks"])
    print("Total chunks:", data["total_chunks"])

    print("Summary consistency: PASSED")


def test_repeat_requests(original_data):

    print("\n" + "=" * 60)
    print("REPEAT REQUEST TEST")

    for attempt in range(1, 4):

        response = requests.get(
            f"{BASE_URL}/api/sources",
            timeout=TIMEOUT
        )

        response.raise_for_status()

        assert response.json() == original_data, (
            "Inventory changed between requests."
        )

        print(f"Request {attempt}: PASSED")

    print("Repeat request test: PASSED")


def main():

    chunks_before = get_stats()

    data = test_sources_endpoint()

    test_response_structure(data)

    test_source_records(data)

    test_summary_consistency(data)

    test_repeat_requests(data)

    chunks_after = get_stats()

    assert chunks_before == chunks_after, (
        "Inventory API changed the database."
    )

    print("\n" + "=" * 60)
    print("KNOWLEDGE SOURCES API TEST SUMMARY")

    print("Test groups passed: 6/6")
    print("Chunks before:", chunks_before)
    print("Chunks after:", chunks_after)

    print("\nAll knowledge sources API checks passed.")


if __name__ == "__main__":
    main()
