
const DOCUMENT_EXTENSIONS = [
  ".pdf",
  ".txt",
  ".docx",
  ".csv",
];

function getSourceLink(source, apiBaseUrl) {
  const name = source?.source;

  if (typeof name !== "string" || !name.trim()) {
    return null;
  }

  // Check whether the source is a website.
  try {
    const url = new URL(name);

    if (
      !["http:", "https:"].includes(url.protocol) ||
      url.username ||
      url.password
    ) {
      return null;
    }

    return {
      href: url.href,
      type: "WEBSITE",
      label: "Open original webpage",
    };
  } catch {
    // Continue checking for a document filename.
  }

  // Reject invalid or unsafe document filenames.
  if (
    /[\\/:<>"|?*\x00-\x1F]/.test(name) ||
    name.length > 150 ||
    name.endsWith(" ") ||
    name.endsWith(".")
  ) {
    return null;
  }

  const extension = DOCUMENT_EXTENSIONS.find(
    (item) => name.toLowerCase().endsWith(item)
  );

  if (!extension) {
    return null;
  }

  const query = new URLSearchParams({
    source: name,
  });

  let href =
    `${apiBaseUrl}/api/documents/view?${query.toString()}`;

  // Open PDFs at the retrieved page.
  if (
    extension === ".pdf" &&
    Number.isSafeInteger(source.page) &&
    source.page > 0
  ) {
    href += `#page=${source.page}`;
  }

  const labels = {
    ".pdf": "Open PDF document",
    ".txt": "Open text document",
    ".docx": "Open Word preview",
    ".csv": "Open CSV table",
  };

  return {
    href,
    type: extension.slice(1).toUpperCase(),
    label: labels[extension],
  };
}

function SourceLink({ source, apiBaseUrl }) {
  const link = getSourceLink(source, apiBaseUrl);

  if (!link) {
    return (
      <span className="source-link-unavailable">
        Source preview unavailable
      </span>
    );
  }

  return (
    <a
      className="source-open-link"
      href={link.href}
      target="_blank"
      rel="noopener noreferrer"
      title={`${link.label} in a new tab`}
      aria-label={`${link.label}: ${source.source} (opens in a new tab)`}
    >
      <span
        className={`source-format ${link.type.toLowerCase()}`}
      >
        {link.type}
      </span>

      <span className="source-link-label">
        {link.label}
      </span>

      <span
        className="source-external-icon"
        aria-hidden="true"
      >
        ↗
      </span>
    </a>
  );
}

export { getSourceLink };

export default SourceLink;
