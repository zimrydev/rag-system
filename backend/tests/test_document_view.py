
import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from docx import Document

from main import app

from services import document_view_service as service
from services import deletion_service


class DocumentViewTests(unittest.TestCase):

    def setUp(self):

        self.temp_directory = tempfile.TemporaryDirectory()

        self.upload_dir = Path(
            self.temp_directory.name
        )

        self.client = TestClient(app)

        self.indexed_sources = set()

        self.path_patch = patch.object(
            deletion_service,
            "UPLOAD_DIR",
            self.upload_dir
        )

        self.index_patch = patch.object(
            service,
            "get_source_chunk_ids",
            side_effect=lambda source: (
                ["test-chunk"]
                if source in self.indexed_sources
                else []
            )
        )

        self.path_patch.start()
        self.index_patch.start()

        self.addCleanup(self.temp_directory.cleanup)
        self.addCleanup(self.client.close)
        self.addCleanup(self.path_patch.stop)
        self.addCleanup(self.index_patch.stop)

    def create_text_file(
        self,
        filename,
        content,
        indexed=True
    ):

        path = self.upload_dir / filename

        path.write_text(
            content,
            encoding="utf-8"
        )

        if indexed:
            self.indexed_sources.add(filename)

        return path

    def view(self, filename):

        return self.client.get(
            "/api/documents/view",
            params={"source": filename}
        )

    def test_01_txt_view(self):

        self.create_text_file(
            "sample.txt",
            "Document viewing test."
        )

        response = self.view("sample.txt")

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "text/plain",
            response.headers["content-type"]
        )

        self.assertEqual(
            response.text,
            "Document viewing test."
        )

    def test_02_pdf_view(self):

        import pymupdf

        path = self.upload_dir / "sample.pdf"

        with pymupdf.open() as pdf:

            page = pdf.new_page()

            page.insert_text(
                (72, 72),
                "PDF viewing test."
            )

            pdf.save(str(path))

        self.indexed_sources.add("sample.pdf")

        response = self.view("sample.pdf")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.headers["content-type"],
            "application/pdf"
        )

        self.assertTrue(
            response.content.startswith(b"%PDF")
        )

        self.assertEqual(
            response.content,
            path.read_bytes()
        )

    def test_03_docx_view(self):

        path = self.upload_dir / "sample.docx"

        document = Document()

        document.add_paragraph(
            "Word document viewing test."
        )

        document.save(path)

        self.indexed_sources.add("sample.docx")

        response = self.view("sample.docx")

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "text/html",
            response.headers["content-type"]
        )

        self.assertIn(
            "Word document viewing test.",
            response.text
        )

    def test_04_csv_view(self):

        self.create_text_file(
            "sample.csv",
            "Package,Price\nNova,5490\nAlpha,3750"
        )

        response = self.view("sample.csv")

        self.assertEqual(response.status_code, 200)

        self.assertIn("<table>", response.text)
        self.assertIn("<th>Package</th>", response.text)
        self.assertIn("<td>Nova</td>", response.text)
        self.assertIn("<td>5490</td>", response.text)

    def test_05_missing_document(self):

        response = self.view("missing.pdf")

        self.assertEqual(response.status_code, 404)

    def test_06_unindexed_document(self):

        self.create_text_file(
            "unindexed.txt",
            "Private unindexed test content.",
            indexed=False
        )

        response = self.view("unindexed.txt")

        self.assertEqual(response.status_code, 404)

    def test_07_missing_original_file(self):

        self.indexed_sources.add("missing.txt")

        response = self.view("missing.txt")

        self.assertEqual(response.status_code, 404)

    def test_08_invalid_filenames(self):

        invalid_sources = [
            "../sample.txt",
            "..\\sample.txt",
            "C:\\Windows\\sample.txt",
            "main.py",
            ".env",
            "CON.txt",
            "sample.txt:stream",
            "https://example.com/",
            "sample.txt.",
            "sample.txt "
        ]

        for source in invalid_sources:

            with self.subTest(source=source):

                response = self.view(source)

                self.assertEqual(
                    response.status_code,
                    400
                )

    def test_09_empty_source(self):

        response = self.view("")

        self.assertEqual(response.status_code, 422)

    def test_10_csv_html_escaping(self):

        payload = '<script>alert("XSS")</script>'

        self.create_text_file(
            "escape.csv",
            f"Content\n{payload}"
        )

        response = self.view("escape.csv")

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            "<script>",
            response.text
        )

        self.assertIn(
            "&lt;script&gt;",
            response.text
        )

    def test_11_docx_html_escaping(self):

        path = self.upload_dir / "escape.docx"

        document = Document()

        document.add_paragraph(
            '<script>alert("XSS")</script>'
        )

        document.save(path)

        self.indexed_sources.add("escape.docx")

        response = self.view("escape.docx")

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            "<script>",
            response.text
        )

        self.assertIn(
            "&lt;script&gt;",
            response.text
        )

    def test_12_security_headers(self):

        self.create_text_file(
            "headers.csv",
            "Name,Value\nTest,123"
        )

        response = self.view("headers.csv")

        expected_headers = {
            "x-content-type-options": "nosniff",
            "x-frame-options": "DENY",
            "cache-control": "no-store",
            "referrer-policy": "no-referrer"
        }

        for header, expected in expected_headers.items():

            with self.subTest(header=header):

                self.assertEqual(
                    response.headers.get(header),
                    expected
                )

        self.assertIn(
            "default-src 'none'",
            response.headers["content-security-policy"]
        )

    def test_13_oversized_document(self):

        path = self.upload_dir / "large.txt"

        with path.open("wb") as file:

            file.truncate(
                service.MAX_FILE_SIZE + 1
            )

        self.indexed_sources.add("large.txt")

        response = self.view("large.txt")

        self.assertEqual(response.status_code, 400)

    def test_14_csv_preview_limit(self):

        rows = ["Name,Value"]

        rows.extend(
            f"Item{i},{i}"
            for i in range(1, 502)
        )

        self.create_text_file(
            "large.csv",
            "\n".join(rows)
        )

        response = self.view("large.csv")

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "<td>Item500</td>",
            response.text
        )

        self.assertNotIn(
            "<td>Item501</td>",
            response.text
        )

        self.assertIn(
            "Preview limited",
            response.text
        )

    def test_15_original_file_unchanged(self):

        path = self.create_text_file(
            "readonly.txt",
            "Original content."
        )

        original_content = path.read_bytes()

        response = self.view("readonly.txt")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            path.read_bytes(),
            original_content
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
