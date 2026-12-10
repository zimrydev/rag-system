
import { useRef, useState } from "react";

const API_BASE_URL = "http://127.0.0.1:8000";
const MAX_WEBSITES = 10;

function normalizeUrl(value) {
  const cleanUrl = value.trim();

  if (!/^https?:\/\//i.test(cleanUrl)) {
    throw new Error("Enter a valid HTTP or HTTPS URL.");
  }

  const parsed = new URL(cleanUrl);

  if (
    parsed.protocol !== "http:" &&
    parsed.protocol !== "https:"
  ) {
    throw new Error("Only HTTP and HTTPS URLs are supported.");
  }

  if (parsed.username || parsed.password) {
    throw new Error("URLs containing credentials are not allowed.");
  }

  if (cleanUrl.length > 2048) {
    throw new Error("Website URL is too long.");
  }

  parsed.hash = "";

  return parsed.href;
}

function WebsiteIngestion({ onSuccess }) {
  const [urls, setUrls] = useState([
    { id: 1, value: "" },
  ]);

  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState([]);
  const [error, setError] = useState("");
  const [refreshWarning, setRefreshWarning] = useState("");

  const nextId = useRef(2);
  const batchLock = useRef(false);

  const enteredCount = urls.filter(
    (item) => item.value.trim()
  ).length;

  const successCount = results.filter(
    (item) => item.status === "success"
  ).length;

  const failedCount = results.filter(
    (item) => item.status === "failed"
  ).length;

  const completedCount = successCount + failedCount;

  const totalChunks = results.reduce(
    (total, item) => total + (item.chunks || 0),
    0
  );

  const progress =
    results.length > 0
      ? Math.round(
          (completedCount / results.length) * 100
        )
      : 0;

  function addUrl() {
    if (batchLock.current) return;

    const id = nextId.current++;

    setUrls((previous) =>
      previous.length >= MAX_WEBSITES
        ? previous
        : [...previous, { id, value: "" }]
    );
  }

  function updateUrl(id, value) {
    if (batchLock.current) return;

    setUrls((previous) =>
      previous.map((item) =>
        item.id === id
          ? { ...item, value }
          : item
      )
    );

    setError("");
  }

  function removeUrl(id) {
    if (batchLock.current) return;

    setUrls((previous) =>
      previous.length === 1
        ? previous
        : previous.filter((item) => item.id !== id)
    );
  }

  function clearBatch() {
    if (batchLock.current) return;

    setUrls([
      { id: nextId.current++, value: "" },
    ]);

    setResults([]);
    setError("");
    setRefreshWarning("");
  }

  function updateResult(id, changes) {
    setResults((previous) =>
      previous.map((item) =>
        item.id === id
          ? { ...item, ...changes }
          : item
      )
    );
  }

  async function handleIngest(event) {
    event.preventDefault();

    if (batchLock.current) return;

    setError("");
    setRefreshWarning("");

    const enteredUrls = urls.filter(
      (item) => item.value.trim()
    );

    if (enteredUrls.length === 0) {
      setError("Please enter at least one website URL.");
      return;
    }

    if (enteredUrls.length > MAX_WEBSITES) {
      setError(
        `Maximum ${MAX_WEBSITES} websites per batch.`
      );
      return;
    }

    const seen = new Set();

    const batch = enteredUrls.map((item) => {
      const originalUrl = item.value.trim();

      try {
        const normalizedUrl = normalizeUrl(originalUrl);

        if (seen.has(normalizedUrl)) {
          return {
            id: item.id,
            url: originalUrl,
            status: "failed",
            message: "Duplicate URL in this batch.",
            chunks: 0,
          };
        }

        seen.add(normalizedUrl);

        return {
          id: item.id,
          url: normalizedUrl,
          status: "pending",
          message: "Waiting to be processed.",
          chunks: 0,
        };
      } catch (err) {
        return {
          id: item.id,
          url: originalUrl,
          status: "failed",
          message:
            err instanceof TypeError
              ? "Please enter a valid website URL."
              : err.message,
          chunks: 0,
        };
      }
    });

    batchLock.current = true;
    setLoading(true);
    setResults(batch);

    const successfulIds = new Set();

    try {
      for (const item of batch) {
        if (item.status === "failed") {
          continue;
        }

        updateResult(item.id, {
          status: "processing",
          message: "Fetching and indexing website...",
        });

        try {
          const response = await fetch(
            `${API_BASE_URL}/api/ingest-url`,
            {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
              },
              body: JSON.stringify({
                url: item.url,
              }),
            }
          );

          const data = await response
            .json()
            .catch(() => ({}));

          if (!response.ok) {
            throw new Error(
              typeof data.detail === "string"
                ? data.detail
                : `Website ingestion failed (HTTP ${response.status}).`
            );
          }

          const chunks = Number(
            data.chunks_processed
          );

          if (!Number.isInteger(chunks) || chunks < 0) {
            throw new Error(
              "Unexpected server response. Check the knowledge inventory."
            );
          }

          successfulIds.add(item.id);

          updateResult(item.id, {
            status: "success",
            message:
              `Indexed successfully. ${chunks} chunk(s) added.`,
            chunks,
          });
        } catch (err) {
          updateResult(item.id, {
            status: "failed",
            message:
              err.message || "Unable to index website.",
            chunks: 0,
          });
        }
      }
    } finally {
      // Remove successful URLs and keep failed URLs
      // available for correction or retry.
      const emptyId = nextId.current++;

      setUrls((previous) => {
        const remaining = previous.filter(
          (item) => !successfulIds.has(item.id)
        );

        return remaining.length > 0
          ? remaining
          : [{ id: emptyId, value: "" }];
      });

      try {
        // Refresh the knowledge inventory once per batch.
        await onSuccess?.();
      } catch {
        setRefreshWarning(
          "Unable to refresh inventory. Use the Refresh button."
        );
      } finally {
        batchLock.current = false;
        setLoading(false);
      }
    }
  }

  return (
    <section className="website-ingestion">
      <h2>Add website knowledge</h2>

      <p className="website-description">
        Enter one or more approved public webpage URLs
        to extract and index their content.
      </p>

      <form
        className="website-form website-batch-form"
        onSubmit={handleIngest}
        noValidate
      >
        <div className="website-url-list">
          {urls.map((item, index) => (
            <div
              className="website-url-item"
              key={item.id}
            >
              <label htmlFor={`website-url-${item.id}`}>
                Website {index + 1}
              </label>

              <div className="website-url-row">
                <input
                  id={`website-url-${item.id}`}
                  type="url"
                  placeholder="https://example.com/"
                  value={item.value}
                  onChange={(event) =>
                    updateUrl(
                      item.id,
                      event.target.value
                    )
                  }
                  disabled={loading}
                  maxLength={2048}
                />

                <button
                  type="button"
                  className="website-remove-button"
                  onClick={() => removeUrl(item.id)}
                  disabled={
                    loading || urls.length === 1
                  }
                  aria-label={`Remove website ${index + 1}`}
                >
                  Remove
                </button>
              </div>
            </div>
          ))}
        </div>

        <button
          type="button"
          className="website-add-button"
          onClick={addUrl}
          disabled={
            loading || urls.length >= MAX_WEBSITES
          }
        >
          + Add another website
        </button>

        <div className="website-batch-info">
          <span>
            {enteredCount} website(s) selected
          </span>

          <span>
            Maximum {MAX_WEBSITES} per batch
          </span>
        </div>

        <div className="website-batch-actions">
          <button
            type="submit"
            disabled={loading || enteredCount === 0}
          >
            {loading
              ? "Processing websites..."
              : `Fetch & Index (${enteredCount})`}
          </button>

          <button
            type="button"
            className="website-clear-button"
            onClick={clearBatch}
            disabled={loading}
          >
            Clear
          </button>
        </div>
      </form>

      {error && (
        <div className="website-error" role="alert">
          {error}
        </div>
      )}

      {refreshWarning && (
        <div className="website-error" role="alert">
          {refreshWarning}
        </div>
      )}

      {results.length > 0 && (
        <div
          className="website-batch-results"
          aria-live="polite"
        >
          <div className="website-progress-heading">
            <strong>
              {loading
                ? "Batch progress"
                : "Batch completed"}
            </strong>

            <span>{progress}%</span>
          </div>

          <progress
            className="website-progress-track"
            value={completedCount}
            max={results.length}
            aria-label="Website batch progress"
          />

          <p className="website-progress-caption">
            {completedCount} of {results.length} processed
          </p>

          <div className="website-result-stats">
            <div className="website-result-stat">
              <strong>{successCount}</strong>
              <span>Successful</span>
            </div>

            <div className="website-result-stat">
              <strong>{failedCount}</strong>
              <span>Failed</span>
            </div>

            <div className="website-result-stat">
              <strong>{totalChunks}</strong>
              <span>Chunks added</span>
            </div>
          </div>

          <div className="website-result-list">
            {results.map((item) => (
              <div
                className={`website-result-item ${item.status}`}
                key={item.id}
              >
                <div className="website-result-content">
                  <strong>{item.url}</strong>
                  <span>{item.message}</span>
                </div>

                <span
                  className={`website-result-status ${item.status}`}
                >
                  {item.status === "processing" && (
                    <span className="spinner" />
                  )}

                  {{
                    pending: "Waiting",
                    processing: "Indexing",
                    success: "Success",
                    failed: "Failed",
                  }[item.status]}
                </span>
              </div>
            ))}
          </div>

          {!loading && (
            <div
              className={
                failedCount === 0
                  ? "website-success"
                  : "website-batch-notice"
              }
              role="status"
            >
              {failedCount === 0
                ? "All websites indexed successfully."
                : successCount === 0
                  ? "No websites were confirmed as indexed. Review the errors above."
                  : "Batch completed with some failures. Successful websites have been indexed."}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export default WebsiteIngestion;
