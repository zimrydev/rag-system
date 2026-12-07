
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from io import BytesIO

import chromadb
import fitz

from docx import Document
from fastapi.testclient import TestClient

from main import app
from services import vector_store as vs


def fake_embeddings(texts):

    return [
        [1.0, 0.0, 0.0]
        for _ in texts
    ]


def create_file(extension, text):

    if extension == ".txt":

        return text.encode("utf-8")

    if extension == ".csv":

        return (
            "Description\n" + text + "\n"
        ).encode("utf-8")

    if extension == ".docx":

        document = Document()

        document.add_paragraph(text)

        output = BytesIO()

        document.save(output)

        return output.getvalue()

    if extension == ".pdf":

        with fitz.open() as document:

            page = document.new_page()

            page.insert_text(
                (72, 72),
                text
            )

            return document.tobytes()

    raise ValueError("Unsupported test format.")


def main():

    db = chromadb.EphemeralClient()

    collection = db.create_collection(
        name="document_replacement_test"
    )

    with TemporaryDirectory() as temp_dir:

        upload_dir = Path(temp_dir)

        with patch.object(
            vs, "get_collection",
            return_value=collection
        ), patch.object(
            vs, "generate_embeddings",
            side_effect=fake_embeddings
        ), patch(
            "services.upload_service.UPLOAD_DIR",
            upload_dir
        ), patch(
            "services.deletion_service.UPLOAD_DIR",
            upload_dir
        ):

            with TestClient(app) as client:

                for extension in [
                    ".txt", ".pdf", ".docx", ".csv"
                ]:

                    filename = "replacement_test" + extension

                    print(
                        "FORMAT TEST:",
                        extension.upper()
                    )

                    old_bytes = create_file(
                        extension,
                        "Package rental: 2500. Code: OLD-1234."
                    )

                    new_bytes = create_file(
                        extension,
                        "Package rental: 3900. Code: NEW-5678."
                    )

                    response = client.post(
                        "/api/upload",
                        files={
                            "file": (
                                filename,
                                old_bytes
                            )
                        }
                    )

                    assert response.status_code == 201, response.text

                    response = client.put(
                        "/api/sources/document",
                        params={"source": filename},
                        files={
                            "file": (
                                filename,
                                new_bytes
                            )
                        }
                    )

                    assert response.status_code == 200, response.text

                    snapshot = vs.snapshot_source_records(
                        filename
                    )

                    content = " ".join(
                        snapshot["documents"]
                    )

                    assert "NEW-5678" in content
                    assert "OLD-1234" not in content

                    assert (
                        upload_dir / filename
                    ).read_bytes() == new_bytes

                    print("Replacement: PASSED")

                    response = client.delete(
                        "/api/sources/document",
                        params={"source": filename}
                    )

                    assert response.status_code == 200

                    assert collection.count() == 0

                    print("Cleanup: PASSED")

                # Prepare document recovery fixture.
                filename = "recovery_test.txt"

                old_bytes = b"Original rental: 2500."
                new_bytes = b"Updated rental: 3900."

                response = client.post(
                    "/api/upload",
                    files={
                        "file": (
                            filename,
                            old_bytes
                        )
                    }
                )

                assert response.status_code == 201

                before = vs.snapshot_source_records(
                    filename
                )

                print("RECOVERY TEST 1: Embedding failure")

                with patch.object(
                    vs,
                    "generate_embeddings",
                    side_effect=RuntimeError(
                        "Simulated embedding failure"
                    )
                ):

                    response = client.put(
                        "/api/sources/document",
                        params={"source": filename},
                        files={
                            "file": (
                                filename,
                                new_bytes
                            )
                        }
                    )

                assert response.status_code == 500

                assert (
                    upload_dir / filename
                ).read_bytes() == old_bytes

                assert vs.snapshot_source_records(
                    filename
                ) == before

                print("PASSED")

                print("RECOVERY TEST 2: Database failure")

                real_delete = collection.delete

                attempts = 0

                def fail_once(*args, **kwargs):

                    nonlocal attempts

                    attempts += 1

                    if attempts == 1:

                        raise RuntimeError(
                            "Simulated database failure"
                        )

                    return real_delete(
                        *args,
                        **kwargs
                    )

                with patch.object(
                    collection,
                    "delete",
                    side_effect=fail_once
                ):

                    response = client.put(
                        "/api/sources/document",
                        params={"source": filename},
                        files={
                            "file": (
                                filename,
                                new_bytes
                            )
                        }
                    )

                assert response.status_code == 500

                assert attempts >= 2

                assert (
                    upload_dir / filename
                ).read_bytes() == old_bytes

                assert vs.snapshot_source_records(
                    filename
                ) == before

                print("PASSED")

                print("RECOVERY TEST 3: Temporary file cleanup")

                assert {
                    path.name
                    for path in upload_dir.iterdir()
                } == {filename}

                print("PASSED")

                response = client.delete(
                    "/api/sources/document",
                    params={"source": filename}
                )

                assert response.status_code == 200

                assert collection.count() == 0

                assert not list(
                    upload_dir.iterdir()
                )

    db.delete_collection(
        name="document_replacement_test"
    )

    print("=" * 60)
    print("DOCUMENT REPLACEMENT TEST SUMMARY")
    print("Supported format tests: 4/4")
    print("Recovery tests: 3/3")
    print("All document replacement checks passed.")


if __name__ == "__main__":
    main()
