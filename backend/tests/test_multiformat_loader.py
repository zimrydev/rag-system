
from pathlib import Path

from services.document_loader import load_document


TEST_DIR = Path.home() / "Desktop" / "rag-test-files"


# Test DOCX

print("=" * 60)

print("DOCX EXTRACTION TEST")

docx_documents = load_document(
    str(TEST_DIR / "apex_enterprise.docx")
)

assert len(docx_documents) == 1

docx_text = docx_documents[0]["text"]

print(docx_text)

assert "APEX-ENT-8624" in docx_text

assert "Rs. 18,500" in docx_text

assert "750 Mbps" in docx_text

assert "2 hours" in docx_text

print("\nDOCX extraction checks passed.")


# Test CSV

print("\n" + "=" * 60)

print("CSV EXTRACTION TEST")

csv_documents = load_document(
    str(TEST_DIR / "telecom_packages.csv")
)

assert len(csv_documents) == 3

expected_codes = [
    "PULSE-HOME-2486",
    "VEL-PRO-9753",
    "QTM-OFF-5831"
]

for index, document in enumerate(csv_documents):

    print("\nSource:", document["source"])

    print("Data row:", document["page"])

    print("Content:")

    print(document["text"])

    assert expected_codes[index] in document["text"]

    assert document["page"] == index + 1

    assert "Package Name:" in document["text"]

    assert "Monthly Rental:" in document["text"]

print("\nCSV extraction checks passed.")

print("\nAll multi-format extraction checks passed.")
