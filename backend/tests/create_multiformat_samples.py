
import csv

from pathlib import Path
from docx import Document


TEST_DIR = Path.home() / "Desktop" / "rag-test-files"

TEST_DIR.mkdir(parents=True, exist_ok=True)


# Create DOCX document

document = Document()

document.add_heading(
    "Apex Enterprise 2026",
    level=1
)

document.add_paragraph(
    "Fictional Telecom Company - Enterprise Services"
)

document.add_paragraph(
    "Package Name: Apex Enterprise 2026"
)

table = document.add_table(rows=1, cols=2)

table.style = "Table Grid"

table.rows[0].cells[0].text = "Parameter"
table.rows[0].cells[1].text = "Value"

details = [
    ("Monthly Data", "1,000 GB"),
    ("Monthly Rental", "Rs. 18,500"),
    ("Activation Fee", "Rs. 5,000"),
    ("Maximum Download Speed", "750 Mbps"),
    ("Minimum Contract Period", "48 months")
]

for parameter, value in details:

    cells = table.add_row().cells

    cells[0].text = parameter
    cells[1].text = value

document.add_heading(
    "Technical Support",
    level=2
)

document.add_paragraph(
    "Enterprise Support Reference Code: APEX-ENT-8624"
)

document.add_paragraph(
    "Guaranteed Service Restoration Time: 2 hours"
)

docx_path = TEST_DIR / "apex_enterprise.docx"

document.save(str(docx_path))


# Create CSV document

csv_path = TEST_DIR / "telecom_packages.csv"

with csv_path.open(
    "w",
    encoding="utf-8",
    newline=""
) as csv_file:

    writer = csv.writer(csv_file)

    writer.writerow([
        "Package Name",
        "Monthly Data",
        "Monthly Rental",
        "Maximum Download Speed",
        "Support Code",
        "Contract Period"
    ])

    writer.writerows([
        [
            "Pulse Home 2026",
            "120 GB",
            "Rs. 2,850",
            "60 Mbps",
            "PULSE-HOME-2486",
            "12 months"
        ],
        [
            "Velocity Pro 2026",
            "450 GB",
            "Rs. 7,900",
            "250 Mbps",
            "VEL-PRO-9753",
            "24 months"
        ],
        [
            "Quantum Office 2026",
            "600 GB",
            "Rs. 10,500",
            "400 Mbps",
            "QTM-OFF-5831",
            "36 months"
        ]
    ])


print("Sample files created successfully.")

print("DOCX:", docx_path)

print("CSV:", csv_path)
