
from services.website_loader import (
    load_website,
    validate_url,
    WebsiteValidationError
)


url = "https://example.com/"

documents = load_website(url)

assert len(documents) == 1

document = documents[0]

print("=" * 60)

print("WEBSITE EXTRACTION TEST")

print("Source:", document["source"])

print("Characters:", len(document["text"]))

print("\nContent:")

print(document["text"])

assert "Example Domain" in document["text"]

assert document["source"] == url

print("\nWebsite extraction checks passed.")


# Test URL validation

invalid_urls = [
    "file:///C:/Windows/system.ini",
    "ftp://example.com",
    "http://localhost:8000",
    "http://127.0.0.1",
    "http://192.168.1.1",
    "http://169.254.169.254",
    "https://example.com:8080",
    "https://user:password@example.com",
    "https://unapproved.example"
]

print("\n" + "=" * 60)

print("URL VALIDATION TEST")

for invalid_url in invalid_urls:

    try:
        validate_url(invalid_url)

    except WebsiteValidationError:

        print("Blocked:", invalid_url)

    else:
        raise AssertionError(
            f"Unsafe URL accepted: {invalid_url}"
        )

print("\nAll URL validation checks passed.")
