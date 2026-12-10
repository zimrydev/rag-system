
import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

// Load only the pure helper from the JSX component.
const component = await readFile(
  new URL(
    "../src/components/SourceLink.jsx",
    import.meta.url
  ),
  "utf8"
);

const helper = component.split(
  "function SourceLink("
)[0];

const { getSourceLink } = await import(
  "data:text/javascript;base64," +
  Buffer.from(
    helper + "\nexport { getSourceLink };"
  ).toString("base64")
);

const API = "http://127.0.0.1:8000";

test("PDF page navigation", () => {
  const link = getSourceLink(
    { source: "sample.pdf", page: 2 },
    API
  );

  assert.equal(
    link.href,
    `${API}/api/documents/view?source=sample.pdf#page=2`
  );
});

test("Supported document formats", () => {
  for (const extension of ["txt", "docx", "csv"]) {
    const link = getSourceLink(
      { source: `sample.${extension}`, page: 1 },
      API
    );

    assert.equal(
      link.href,
      `${API}/api/documents/view?source=sample.${extension}`
    );
  }
});

test("Filename encoding", () => {
  const link = getSourceLink(
    { source: "My report & notes.pdf", page: 1 },
    API
  );

  const url = new URL(link.href);

  assert.equal(
    url.searchParams.get("source"),
    "My report & notes.pdf"
  );
});

test("HTTP and HTTPS website links", () => {
  for (const protocol of ["http", "https"]) {
    const source = `${protocol}://example.com/`;

    const link = getSourceLink({ source }, API);

    assert.equal(link.href, source);
    assert.equal(link.type, "WEBSITE");
  }
});

test("Unsafe URL protocols rejected", () => {
  const sources = [
    "javascript:alert(1)",
    "data:text/html,hello",
    "file:///C:/sample.txt",
    "ftp://example.com/sample.txt",
  ];

  for (const source of sources) {
    assert.equal(
      getSourceLink({ source }, API),
      null
    );
  }
});

test("Unsafe filenames rejected", () => {
  const sources = [
    "../sample.txt",
    "..\\sample.txt",
    "C:\\Windows\\sample.txt",
    "sample.txt:stream",
    "main.py",
    ".env",
    "sample.pdf ",
  ];

  for (const source of sources) {
    assert.equal(
      getSourceLink({ source }, API),
      null
    );
  }
});

test("Missing source rejected", () => {
  for (const source of [null, {}, { source: "" }]) {
    assert.equal(getSourceLink(source, API), null);
  }
});

test("Invalid PDF page ignored", () => {
  for (const page of [0, -1, 1.5, null, "2"]) {
    const link = getSourceLink(
      { source: "sample.pdf", page },
      API
    );

    assert.equal(
      link.href,
      `${API}/api/documents/view?source=sample.pdf`
    );
  }
});

test("Website credentials rejected", () => {
  assert.equal(
    getSourceLink(
      { source: "https://user:password@example.com/" },
      API
    ),
    null
  );
});
