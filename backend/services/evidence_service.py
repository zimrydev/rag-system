
import re

from services.vector_store import get_indexed_chunks


PACKAGE_PATTERN = re.compile(
    r"^\s*Package\s+Name\s*:\s*([^\r\n]+)",
    re.IGNORECASE | re.MULTILINE
)


def normalize_text(text: str) -> str:

    return " ".join(
        re.findall(r"\w+", text.casefold())
    )


def contains_phrase(text: str, phrase: str) -> bool:

    normalized_text = normalize_text(text)
    normalized_phrase = normalize_text(phrase)

    if not normalized_phrase:
        return False

    return (
        f" {normalized_phrase} "
        in f" {normalized_text} "
    )


def build_entity_catalog(
    chunks: list[dict]
) -> dict:

    catalog = {}

    for chunk in chunks:

        matches = PACKAGE_PATTERN.findall(
            chunk["text"]
        )

        for match in matches:

            entity_name = match.strip()
            key = normalize_text(entity_name)

            if not key:
                continue

            if key not in catalog:

                catalog[key] = {
                    "name": entity_name,
                    "locations": set()
                }

            catalog[key]["locations"].add((
                chunk["source"],
                chunk["page"]
            ))

    return catalog


def find_matching_entities(
    question: str,
    catalog: dict
) -> list[dict]:

    matched = []

    for key, entity in catalog.items():

        # Match the full package name first.
        if contains_phrase(question, key):

            matched.append(entity)
            continue

        # Allow names without a trailing year.
        alias = re.sub(
            r"\s+\d{4}$",
            "",
            key
        )

        if alias == key:
            continue

        if not contains_phrase(question, alias):
            continue

        # Do not match an explicitly different year.
        year_match = re.search(
            rf"\b{re.escape(alias)}\s+(\d{{4}})\b",
            normalize_text(question)
        )

        if year_match:
            continue

        matched.append(entity)

    return matched


def build_location_filter(
    entities: list[dict]
) -> dict | None:

    locations = set()

    for entity in entities:

        locations.update(
            entity["locations"]
        )

    filters = []

    for source, page in sorted(locations):

        filters.append({
            "$and": [
                {"source": source},
                {"page": page}
            ]
        })

    if not filters:
        return None

    if len(filters) == 1:
        return filters[0]

    return {"$or": filters}


def resolve_evidence(question: str) -> dict:

    chunks = get_indexed_chunks()

    catalog = build_entity_catalog(chunks)

    entities = find_matching_entities(
        question,
        catalog
    )

    return {
        "matched_entities": [
            entity["name"]
            for entity in entities
        ],
        "where": build_location_filter(
            entities
        )
    }

ATTRIBUTE_RULES = {
    "monthly_rental": (
        "monthly rental",
        "monthly rent",
        "monthly charge",
        "monthly fee",
    ),
    "activation_fee": (
        "activation fee",
        "activation charge",
    ),
    "download_speed": (
        "download speed",
        "maximum speed",
        "max speed",
    ),
    "support_code": (
        "support reference code",
        "support code",
    ),
    "router_warranty": (
        "router warranty",
        "warranty period",
        "warranty",
    ),
    "contract_period": (
        "contract period",
        "contract duration",
        "minimum contract",
    ),
    "monthly_data": (
        "monthly data",
        "data allowance",
        "data quota",
    ),
    "installation_time": (
        "installation time",
    ),
    "termination_fee": (
        "termination fee",
        "cancellation fee",
    ),
    "restoration_time": (
        "restoration time",
    ),
}


def detect_requested_attributes(
    question: str
) -> list[str]:

    attributes = []

    for attribute, phrases in ATTRIBUTE_RULES.items():

        if any(
            contains_phrase(question, phrase)
            for phrase in phrases
        ):
            attributes.append(attribute)

    return attributes


def is_missing_named_entity(
    question: str,
    evidence: dict
) -> bool:

    if evidence["matched_entities"]:
        return False

    attributes = detect_requested_attributes(
        question
    )

    if not attributes:
        return False

    # Conservative detection of explicitly named,
    # year-qualified package requests.
    pattern = (
        r"\b(?:for|of)\s+"
        r"[A-Z][\w-]*"
        r"(?:\s+[A-Z][\w-]*)*"
        r"\s+\d{4}\b"
    )

    return bool(re.search(pattern, question))


def find_missing_attributes(
    question: str,
    chunks: list[dict]
) -> list[str]:

    attributes = detect_requested_attributes(
        question
    )

    context = "\n".join(
        chunk["text"]
        for chunk in chunks
    )

    missing = []

    for attribute in attributes:

        phrases = ATTRIBUTE_RULES[attribute]

        available = any(
            contains_phrase(context, phrase)
            for phrase in phrases
        )

        if not available:
            missing.append(attribute)

    return missing
