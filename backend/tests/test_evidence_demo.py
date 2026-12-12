
from pprint import pprint

from services.evidence_service import (
    build_entity_catalog,
    resolve_evidence
)

from services.vector_store import (
    get_indexed_chunks,
    search_chunks
)


QUESTIONS = [
    "What is the router warranty for Alpha Connect 2026?",
    "What is the download speed of Alpha Connect?",
    "What is the router warranty for Nova Fiber 2026?",
    "How much does Apex Enterprise cost?",
    "What is the support code for Quantum Office?",
    "What is the monthly rental for Galaxy Ultra 2099?",
    "What does the Python website say about Python?",
    "Compare Alpha Connect and Nova Fiber.",
    "What is the rental for Alpha Connect 2099?"
]


def main():

    chunks = get_indexed_chunks()

    catalog = build_entity_catalog(chunks)

    print("=" * 60)
    print("DISCOVERED ENTITY CATALOG")
    print("=" * 60)

    for entity in catalog.values():

        print(f"\nEntity: {entity['name']}")

        for location in sorted(entity["locations"]):

            print(f"Location: {location}")

    for question in QUESTIONS:

        print("\n" + "=" * 60)
        print(f"Question: {question}")

        evidence = resolve_evidence(question)

        pprint(evidence)

        if evidence["where"] is None:

            print("No entity filter available.")
            continue

        results = search_chunks(
            question,
            top_k=5,
            where=evidence["where"]
        )

        print("\nFiltered retrieval:")

        for chunk in results:

            print(
                f"Source: {chunk['source']} | "
                f"Page: {chunk['page']} | "
                f"Chunk: {chunk['chunk_index']}"
            )

            print(chunk["text"])
            print("-" * 40)


if __name__ == "__main__":
    main()
