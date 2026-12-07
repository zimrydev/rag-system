
from services.knowledge_service import (
    get_source_type,
    list_knowledge_sources,
    get_knowledge_summary
)

from services.vector_store import get_chunk_count


def test_source_types():

    print("=" * 60)
    print("SOURCE TYPE TEST")

    test_cases = {
        "sample.txt": "txt",
        "telecom_test.pdf": "pdf",
        "apex_enterprise.docx": "docx",
        "telecom_packages.csv": "csv",
        "https://example.com/": "website",
        "https://example.com/test.pdf": "website",
        "unknown.xyz": "unknown"
    }

    for source, expected in test_cases.items():

        result = get_source_type(source)

        print(f"{source} -> {result}")

        assert result == expected, (
            f"Incorrect source type for {source}"
        )

    print("\nAll source type checks passed.")


def test_source_inventory():

    print("\n" + "=" * 60)
    print("KNOWLEDGE SOURCE INVENTORY")

    sources = list_knowledge_sources()

    print("Total unique sources:", len(sources))

    for index, source in enumerate(sources, start=1):

        print("\nSource", index)
        print("Name:", source["source"])
        print("Type:", source["source_type"])
        print("Chunks:", source["chunk_count"])

        assert source["chunk_count"] > 0

    source_names = [
        source["source"]
        for source in sources
    ]

    assert len(source_names) == len(set(source_names)), (
        "Duplicate sources found in inventory."
    )

    expected_sources = [
        "sample.txt",
        "telecom_test.pdf",
        "orbit_mobile.txt",
        "apex_enterprise.docx",
        "telecom_packages.csv",
        "https://example.com/"
    ]

    for expected in expected_sources:

        assert expected in source_names, (
            f"Expected source not found: {expected}"
        )

    print("\nSource inventory checks passed.")


def test_knowledge_summary():

    print("\n" + "=" * 60)
    print("KNOWLEDGE BASE SUMMARY")

    summary = get_knowledge_summary()

    print("Total sources:", summary["total_sources"])
    print("Total documents:", summary["total_documents"])
    print("Total websites:", summary["total_websites"])
    print("Unknown sources:", summary["total_unknown_sources"])
    print("Total chunks:", summary["total_chunks"])
    print("Ungrouped chunks:", summary["ungrouped_chunks"])

    calculated_chunks = sum(
        source["chunk_count"]
        for source in summary["sources"]
    )

    print("Calculated chunks:", calculated_chunks)

    assert summary["total_chunks"] == get_chunk_count()

    assert calculated_chunks == summary["total_chunks"], (
        "Grouped chunk count does not match database."
    )

    assert summary["ungrouped_chunks"] == 0

    assert (
        summary["total_documents"]
        + summary["total_websites"]
        + summary["total_unknown_sources"]
        == summary["total_sources"]
    )

    print("\nKnowledge summary checks passed.")


if __name__ == "__main__":

    chunks_before = get_chunk_count()

    test_source_types()
    test_source_inventory()
    test_knowledge_summary()

    chunks_after = get_chunk_count()

    assert chunks_before == chunks_after, (
        "Inventory operations changed the database."
    )

    print("\n" + "=" * 60)
    print("Chunks before:", chunks_before)
    print("Chunks after:", chunks_after)
    print("All knowledge service checks passed.")
