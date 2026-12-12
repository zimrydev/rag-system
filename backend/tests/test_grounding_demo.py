
from services.chat_service import process_chat


TEST_CASES = [
    (
        "What is the monthly rental for Nova Fiber 2026?",
        "5,490",
    ),
    (
        "What is the monthly rental for Apex Enterprise 2026?",
        "18,500",
    ),
    (
        "What is the support reference code for Alpha Connect 2026?",
        "ZIM-RAG-7821",
    ),
    (
        "What is the maximum download speed of Nova Fiber 2026?",
        "150 Mbps",
    ),
    (
        "What is the router warranty for Nova Fiber 2026?",
        "18 months",
    ),
    (
        "What is the monthly rental for Galaxy Ultra 2099?",
        "I could not find the answer",
    ),
    (
        "What is the support reference code for Diamond Fiber 2030?",
        "I could not find the answer",
    ),
    (
        "What is the maximum download speed of SuperNet Ultra 2099?",
        "I could not find the answer",
    ),
    (
        "What is the router warranty for Alpha Connect 2026?",
        "I could not find the answer",
    ),
]


def main():

    passed = 0

    for question, expected in TEST_CASES:

        result = process_chat(
            question=question,
            mode="knowledge",
        )

        answer = result["answer"]

        correct = expected.casefold() in answer.casefold()

        passed += int(correct)

        print("\n" + "=" * 60)
        print(f"Question: {question}")
        print(f"Expected: {expected}")
        print(f"Answer: {answer}")
        print(
            f"Status: {'PASSED' if correct else 'FAILED'}"
        )

    print("\n" + "=" * 60)
    print("RAG GROUNDING TEST SUMMARY")
    print(f"Passed: {passed}/{len(TEST_CASES)}")
    print(f"Failed: {len(TEST_CASES) - passed}")
    print(
        f"Accuracy: {passed / len(TEST_CASES) * 100:.2f}%"
    )


if __name__ == "__main__":
    main()
