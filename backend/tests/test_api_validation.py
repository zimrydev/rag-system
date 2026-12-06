
import requests


BASE_URL = "http://127.0.0.1:8000"


TEST_CASES = [
    {
        "name": "Empty question",
        "endpoint": "/api/chat",
        "payload": {"question": ""},
        "expected": {400, 422}
    },
    {
        "name": "Whitespace question",
        "endpoint": "/api/chat",
        "payload": {"question": "   "},
        "expected": {400, 422}
    },
    {
        "name": "Missing question",
        "endpoint": "/api/chat",
        "payload": {},
        "expected": {422}
    },
    {
        "name": "Invalid top_k",
        "endpoint": "/api/chat",
        "payload": {
            "question": "Test question",
            "top_k": 0
        },
        "expected": {400, 422}
    },
    {
        "name": "Unsupported URL protocol",
        "endpoint": "/api/ingest-url",
        "payload": {
            "url": "ftp://example.com"
        },
        "expected": {400}
    },
    {
        "name": "Localhost URL",
        "endpoint": "/api/ingest-url",
        "payload": {
            "url": "http://localhost:8000"
        },
        "expected": {400}
    },
    {
        "name": "Private network URL",
        "endpoint": "/api/ingest-url",
        "payload": {
            "url": "http://192.168.1.1"
        },
        "expected": {400}
    },
    {
        "name": "Unapproved website",
        "endpoint": "/api/ingest-url",
        "payload": {
            "url": "https://unapproved.example/"
        },
        "expected": {400}
    },
    {
        "name": "Duplicate website",
        "endpoint": "/api/ingest-url",
        "payload": {
            "url": "https://example.com/"
        },
        "expected": {409}
    }
]


def main():

    passed_count = 0

    for test in TEST_CASES:

        print("\n" + "=" * 60)

        print("Test:", test["name"])

        response = requests.post(
            BASE_URL + test["endpoint"],
            json=test["payload"],
            timeout=30
        )

        passed = (
            response.status_code
            in test["expected"]
        )

        print("Expected:", test["expected"])

        print("Received:", response.status_code)

        print("Response:", response.text)

        print(
            "Status:",
            "PASSED" if passed else "FAILED"
        )

        if passed:
            passed_count += 1

    total = len(TEST_CASES)

    print("\n" + "=" * 60)

    print("API VALIDATION SUMMARY")

    print(f"Passed: {passed_count}/{total}")

    assert passed_count == total, (
        "API validation tests failed."
    )

    print("All API validation checks passed.")


if __name__ == "__main__":
    main()
