
import time
import requests


BASE_URL = "http://127.0.0.1:8000"

TIMEOUT = 180


TEST_CASES = [
    {
        "name": "TXT - Alpha Connect",
        "question": (
            "What is the monthly rental "
            "for Alpha Connect 2026?"
        ),
        "expected": "3,750",
        "source": "sample.txt"
    },
    {
        "name": "TXT - Orbit Mobile",
        "question": (
            "What is the customer support "
            "reference code for Orbit Mobile 2026?"
        ),
        "expected": "ORBIT-MOB-4518",
        "source": "orbit_mobile.txt"
    },
    {
        "name": "PDF - Nova Fiber",
        "question": (
            "What is the technical support "
            "reference code for Nova Fiber 2026?"
        ),
        "expected": "NOVA-TECH-9632",
        "source": "telecom_test.pdf"
    },
    {
        "name": "DOCX - Apex Enterprise",
        "question": (
            "What is the enterprise support "
            "reference code for Apex Enterprise 2026?"
        ),
        "expected": "APEX-ENT-8624",
        "source": "apex_enterprise.docx"
    },
    {
        "name": "CSV - Quantum Office",
        "question": (
            "What is the support code "
            "for Quantum Office 2026?"
        ),
        "expected": "QTM-OFF-5831",
        "source": "telecom_packages.csv"
    },
    {
        "name": "Website - Example Domain",
        "question": (
            "What is the purpose of Example Domain "
            "according to its website?"
        ),
        "expected": "example",
        "source": "https://example.com/"
    }
]


def test_health():

    response = requests.get(
        f"{BASE_URL}/health",
        timeout=10
    )

    response.raise_for_status()

    print("Backend health: PASSED")


def get_stats():

    response = requests.get(
        f"{BASE_URL}/api/stats",
        timeout=10
    )

    response.raise_for_status()

    return response.json()["stored_chunks"]


def run_chat_test(test_case):

    print("\n" + "=" * 60)

    print("Test:", test_case["name"])

    print("Question:", test_case["question"])

    start_time = time.perf_counter()

    response = requests.post(
        f"{BASE_URL}/api/chat",
        json={
            "question": test_case["question"],
            "top_k": 3
        },
        timeout=TIMEOUT
    )

    elapsed = time.perf_counter() - start_time

    response.raise_for_status()

    data = response.json()

    answer = data["answer"]

    sources = data.get("sources", [])

    answer_correct = (
        test_case["expected"].lower()
        in answer.lower()
    )

    source_retrieved = any(
        source["source"] == test_case["source"]
        for source in sources
    )

    evidence_retrieved = any(
        source["source"] == test_case["source"]
        and test_case["expected"].lower()
        in source.get("text", "").lower()
        for source in sources
    )

    passed = (
        answer_correct
        and source_retrieved
        and evidence_retrieved
    )

    print("Answer:", answer)

    print("Expected:", test_case["expected"])

    print("Answer check:", answer_correct)

    print("Source retrieved:", source_retrieved)

    print("Evidence retrieved:", evidence_retrieved)

    print(f"Response time: {elapsed:.2f} seconds")

    for source in sources:

        print(
            f"Source: {source['source']} | "
            f"Distance: {source['distance']}"
        )

    print("Status:", "PASSED" if passed else "FAILED")

    return passed, elapsed


def main():

    print("RAG API INTEGRATION TEST")

    test_health()

    chunks_before = get_stats()

    print("Stored chunks:", chunks_before)

    passed_count = 0

    response_times = []

    for test_case in TEST_CASES:

        try:

            passed, elapsed = run_chat_test(test_case)

            response_times.append(elapsed)

            if passed:
                passed_count += 1

        except requests.exceptions.RequestException as error:

            print("Request failed:", error)

    chunks_after = get_stats()

    total = len(TEST_CASES)

    print("\n" + "=" * 60)

    print("INTEGRATION TEST SUMMARY")

    print(f"Passed: {passed_count}/{total}")

    print(f"Failed: {total - passed_count}")

    print(
        f"Pass rate: "
        f"{passed_count / total * 100:.1f}%"
    )

    if response_times:

        average = (
            sum(response_times)
            / len(response_times)
        )

        print(
            f"Average response time: "
            f"{average:.2f} seconds"
        )

        print(
            f"Fastest response: "
            f"{min(response_times):.2f} seconds"
        )

        print(
            f"Slowest response: "
            f"{max(response_times):.2f} seconds"
        )

    print("Chunks before testing:", chunks_before)

    print("Chunks after testing:", chunks_after)

    assert chunks_before == chunks_after, (
        "Chat requests unexpectedly changed the database."
    )

    assert passed_count == total, (
        "One or more integration tests failed."
    )

    print("\nAll API integration checks passed.")


if __name__ == "__main__":
    main()
