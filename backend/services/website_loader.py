
import ipaddress
import socket

from urllib.parse import urlsplit, urlunsplit

import requests

from bs4 import BeautifulSoup


MAX_RESPONSE_BYTES = 2 * 1024 * 1024

MAX_TEXT_LENGTH = 50_000

REQUEST_TIMEOUT = (5, 15)

ALLOWED_HOSTS = {
    "example.com",
    "www.example.com",
    "www.python.org",
    "docs.python.org",
}


class WebsiteValidationError(ValueError):
    pass


def validate_url(url: str) -> str:

    url = url.strip()

    if not url or len(url) > 2048:
        raise WebsiteValidationError(
            "Invalid website URL."
        )

    try:
        parsed = urlsplit(url)
        port = parsed.port

    except ValueError as error:
        raise WebsiteValidationError(
            "Invalid website URL."
        ) from error

    if parsed.scheme not in {"http", "https"}:
        raise WebsiteValidationError(
            "Only HTTP and HTTPS URLs are supported."
        )

    if not parsed.hostname:
        raise WebsiteValidationError(
            "Website hostname is missing."
        )

    if parsed.username or parsed.password:
        raise WebsiteValidationError(
            "URLs containing credentials are not allowed."
        )

    expected_port = (
        443 if parsed.scheme == "https" else 80
    )

    if port is not None and port != expected_port:
        raise WebsiteValidationError(
            "Non-standard ports are not allowed."
        )

    hostname = parsed.hostname.lower()

    if hostname not in ALLOWED_HOSTS:
        raise WebsiteValidationError(
            "This website domain is not approved."
        )

    try:
        addresses = socket.getaddrinfo(
            hostname,
            expected_port,
            type=socket.SOCK_STREAM
        )

    except socket.gaierror as error:
        raise WebsiteValidationError(
            "Unable to resolve website hostname."
        ) from error

    for address in addresses:

        ip = ipaddress.ip_address(
            address[4][0]
        )

        if not ip.is_global:
            raise WebsiteValidationError(
                "Private or restricted network addresses "
                "are not allowed."
            )

    return urlunsplit((
        parsed.scheme,
        hostname,
        parsed.path or "/",
        parsed.query,
        ""
    ))


def load_website(url: str) -> list[dict]:

    url = validate_url(url)

    headers = {
        "User-Agent": "RAGKnowledgeAssistant/1.0",
        "Accept": "text/html,application/xhtml+xml"
    }

    with requests.Session() as session:

        session.trust_env = False

        with session.get(
            url,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
            stream=True
        ) as response:

            if 300 <= response.status_code < 400:
                raise WebsiteValidationError(
                    "Website redirects are not supported. "
                    "Please enter the final webpage URL."
                )

            response.raise_for_status()

            content_type = response.headers.get(
                "Content-Type", ""
            ).lower()

            if not any(
                content_type.startswith(value)
                for value in (
                    "text/html",
                    "application/xhtml+xml"
                )
            ):
                raise WebsiteValidationError(
                    "The URL must return an HTML webpage."
                )

            content = bytearray()

            for block in response.iter_content(
                chunk_size=8192
            ):

                content.extend(block)

                if len(content) > MAX_RESPONSE_BYTES:
                    raise WebsiteValidationError(
                        "Website response exceeds 2 MB."
                    )

    soup = BeautifulSoup(
        bytes(content),
        "html.parser"
    )

    title = (
        soup.title.get_text(strip=True)
        if soup.title
        else url
    )

    for element in soup.select(
        "script, style, nav, footer, header, "
        "aside, iframe, noscript, form, svg"
    ):
        element.decompose()

    main_content = (
        soup.find("main")
        or soup.find("article")
        or soup.body
        or soup
    )

    lines = [
        " ".join(line.split())
        for line in main_content.get_text(
            separator="\n",
            strip=True
        ).splitlines()
    ]

    text = "\n".join(
        line for line in lines if line
    ).strip()

    if not text:
        raise WebsiteValidationError(
            "No readable website content was found."
        )

    if len(text) > MAX_TEXT_LENGTH:
        raise WebsiteValidationError(
            "Website text exceeds the supported limit."
        )

    return [
        {
            "text": f"Website Title: {title}\n\n{text}",
            "source": url,
            "page": 1
        }
    ]
