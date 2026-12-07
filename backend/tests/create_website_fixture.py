
from services.vector_store import (
    add_chunks,
    get_source_chunk_ids,
    get_chunk_count
)


TEST_URL = (
    "https://rag-deletion-test.invalid/"
    "saturn-package"
)


def main():

    print("=" * 60)
    print("CREATE WEBSITE DELETION FIXTURE")

    if get_source_chunk_ids(TEST_URL):

        raise RuntimeError(
            "Test website already exists. "
            "Inspect the inventory before continuing."
        )

    before = get_chunk_count()

    chunks = [
        {
            "text": (
                "Fictional Saturn Web 2026 package. "
                "Monthly data: 90 GB. "
                "Monthly rental: Rs. 2468. "
                "Support reference code: WEB-DELETE-5839."
            ),
            "source": TEST_URL,
            "page": 1,
            "chunk_index": 0
        }
    ]

    added = add_chunks(chunks)

    after = get_chunk_count()

    assert added == 1
    assert after == before + 1

    print("Test website:", TEST_URL)
    print("Chunks added:", added)
    print("Chunks before:", before)
    print("Chunks after:", after)

    print("Website fixture created successfully.")


if __name__ == "__main__":
    main()
