
from pathlib import Path

import pymupdf


BASE_DIR = Path(__file__).resolve().parents[1]

UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

PDF_PATH = UPLOAD_DIR / "telecom_test.pdf"


def create_sample_pdf():

    document = pymupdf.open()

    page1 = document.new_page()

    page1.insert_text(
        (50, 60),
        "Fictional Telecom Company",
        fontsize=20
    )

    page1.insert_text(
        (50, 110),
        """Package Name: Nova Fiber 2026

Monthly Data: 300 GB
Monthly Rental: Rs. 5,490
Activation Fee: Rs. 1,250
Maximum Download Speed: 150 Mbps

The package includes a free Wi-Fi 6 router.
Minimum Contract Period: 24 months.""",
        fontsize=12
    )

    page2 = document.new_page()

    page2.insert_text(
        (50, 60),
        "Technical and Customer Support",
        fontsize=20
    )

    page2.insert_text(
        (50, 110),
        """Package Name: Nova Fiber 2026

Technical Support Reference Code: NOVA-TECH-9632

Installation Time: 3 working days
Router Warranty: 18 months
Service Availability: 24 hours per day

The early termination fee is Rs. 8,500.""",
        fontsize=12
    )

    document.save(str(PDF_PATH))

    document.close()

    print("PDF created successfully.")
    print("Location:", PDF_PATH)


if __name__ == "__main__":
    create_sample_pdf()
