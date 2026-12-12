
from services.vector_store import search_chunks


QUESTIONS = [
    "What is the maximum download speed of SuperNet Ultra 2099?",
    "What is the router warranty for Alpha Connect 2026?",
    "What is the monthly rental for Galaxy Ultra 2099?",
    "What is the router warranty for Nova Fiber 2026?",
    "What is the maximum download speed of Alpha Connect 2026?",
    "What is the support reference code for Alpha Connect 2026?",
]


def main():

    for question in QUESTIONS:

        print("\n" + "=" * 75)
        print(f"QUESTION: {question}")
        print("=" * 75)

        chunks = search_chunks(
            question,
            top_k=5,
        )

        if not chunks:
            print("No chunks retrieved.")
            continue

        for rank, chunk in enumerate(chunks, start=1):

            print(f"\nRETRIEVAL RANK: {rank}")
            print(f"Source: {chunk.get('source')}")
            print(f"Page: {chunk.get('page')}")
            print(f"Chunk index: {chunk.get('chunk_index')}")
            print(f"Distance: {chunk.get('distance')}")

            print("\nCONTENT:")
            print(chunk.get("text"))

            print("-" * 75)


if __name__ == "__main__":
    main()
