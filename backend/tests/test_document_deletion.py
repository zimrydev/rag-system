
from pathlib import Path
from uuid import uuid4

import requests


BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 60

UPLOAD_DIR = (
    Path(__file__).resolve().parents[1]
    / "uploads"
)


def get_inventory():

    response = requests.get(
        f"{BASE_URL}/api/sources",
        timeout=TIMEOUT
    )

    response.raise_for_status()

    return response.json()


def get_source_names(inventory):

    return {
        item["source"]
        for item in inventory["sources"]
    }


def test_document_lifecycle():

    print("=" * 60)
    print("DOCUMENT DELETION LIFECYCLE TEST")

    before = get_inventory()

    filename = f"deletion_test_{uuid4().hex}.txt"

    content = (
        "Fictional Mercury Test Package. "
        "Monthly rental: Rs. 1234. "
        "Support code: DELETE-TEST-9274."
    )

    print("Original sources:", before["total_sources"])
    print("Original chunks:", before["total_chunks"])
    print("Test filename:", filename)

    # Upload a uniquely named test document.
    response = requests.post(
        f"{BASE_URL}/api/upload",
        files={
            "file": (
                filename,
                content.encode("utf-8"),
                "text/plain"
            )
        },
        timeout=TIMEOUT
    )

    response.raise_for_status()

    upload_result = response.json()

    added_chunks = upload_result["chunks_processed"]

    assert added_chunks > 0

    print("Upload: PASSED")
    print("Added chunks:", added_chunks)

    after_upload = get_inventory()

    assert filename in get_source_names(after_upload)

    assert (
        after_upload["total_sources"]
        == before["total_sources"] + 1
    )

    assert (
        after_upload["total_chunks"]
        == before["total_chunks"] + added_chunks
    )

    assert (UPLOAD_DIR / filename).is_file()

    print("Inventory after upload: PASSED")
    print("Uploaded file exists: PASSED")

    # Delete the temporary document.
    response = requests.delete(
        f"{BASE_URL}/api/sources/document",
        params={"source": filename},
        timeout=TIMEOUT
    )

    response.raise_for_status()

    result = response.json()

    assert result["status"] == "success"
    assert result["source"] == filename
    assert result["deleted_chunks"] == added_chunks
    assert result["file_existed"] is True
    assert result["file_deleted"] is True
    assert result["cleanup_pending"] is False

    print("Document deletion: PASSED")

    after_delete = get_inventory()

    assert filename not in get_source_names(after_delete)

    assert not (UPLOAD_DIR / filename).exists()

    assert after_delete == before

    assert (
        result["remaining_chunks"]
        == before["total_chunks"]
    )

    print("Uploaded file removal: PASSED")
    print("Original inventory preserved: PASSED")

    # Repeated deletion should fail safely.
    response = requests.delete(
        f"{BASE_URL}/api/sources/document",
        params={"source": filename},
        timeout=TIMEOUT
    )

    assert response.status_code == 404

    print("Repeated deletion: PASSED")


def test_invalid_sources():

    print("\n" + "=" * 60)
    print("INVALID DOCUMENT SOURCE TEST")

    before = get_inventory()

    test_cases = [
        (f"missing_{uuid4().hex}.txt", 404),
        ("../sample.txt", 400),
        ("../../main.py", 400),
        (r"C:\Windows\test.txt", 400),
        ("https://example.com/", 400),
        ("test.exe", 400),
        ("CON.txt", 400),
        ("", 422)
    ]

    for source, expected_status in test_cases:

        response = requests.delete(
            f"{BASE_URL}/api/sources/document",
            params={"source": source},
            timeout=TIMEOUT
        )

        print(
            f"Source: {source!r} | "
            f"Expected: {expected_status} | "
            f"Received: {response.status_code}"
        )

        assert response.status_code == expected_status

        print("Status: PASSED")

    assert get_inventory() == before

    print("Invalid requests did not change inventory.")


def test_missing_uploaded_file():

    print("\n" + "=" * 60)
    print("MISSING UPLOADED FILE TEST")

    before = get_inventory()

    filename = f"missing_file_test_{uuid4().hex}.txt"

    response = requests.post(
        f"{BASE_URL}/api/upload",
        files={
            "file": (
                filename,
                b"Temporary missing-file deletion test.",
                "text/plain"
            )
        },
        timeout=TIMEOUT
    )

    response.raise_for_status()

    added_chunks = response.json()["chunks_processed"]

    file_path = UPLOAD_DIR / filename

    assert file_path.is_file()

    # Simulate a missing original file.
    # Only remove the uniquely named test file.
    file_path.unlink()

    assert not file_path.exists()

    response = requests.delete(
        f"{BASE_URL}/api/sources/document",
        params={"source": filename},
        timeout=TIMEOUT
    )

    response.raise_for_status()

    result = response.json()

    assert result["status"] == "success"
    assert result["file_existed"] is False
    assert result["file_deleted"] is False
    assert result["deleted_chunks"] == added_chunks
    assert result["cleanup_pending"] is False

    assert get_inventory() == before

    print("Missing file handling: PASSED")
    print("Original inventory preserved: PASSED")


def main():

    before = get_inventory()

    test_document_lifecycle()

    test_invalid_sources()

    test_missing_uploaded_file()

    after = get_inventory()

    assert before == after

    print("\n" + "=" * 60)
    print("DOCUMENT DELETION TEST SUMMARY")
    print("Test groups passed: 3/3")
    print("Sources before:", before["total_sources"])
    print("Sources after:", after["total_sources"])
    print("Chunks before:", before["total_chunks"])
    print("Chunks after:", after["total_chunks"])
    print("All document deletion checks passed.")


if __name__ == "__main__":
    main()
