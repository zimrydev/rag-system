
import { useEffect, useRef, useState } from "react";

const DOCUMENT_TYPES = ["pdf", "txt", "docx", "csv"];
const MAX_FILE_SIZE = 10 * 1024 * 1024;

function KnowledgeManagement({
  apiBaseUrl,
  refreshKey,
  onKnowledgeChange,
}) {
  const [inventory, setInventory] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [isOpen, setIsOpen] = useState(false);
  const [refreshCount, setRefreshCount] = useState(0);

  // Management operation states
  const [selectedAction, setSelectedAction] = useState(null);
  const [replacementFile, setReplacementFile] = useState(null);
  const [operationLoading, setOperationLoading] = useState(false);
  const [operationError, setOperationError] = useState("");
  const [operationSuccess, setOperationSuccess] = useState("");
  const [operationWarning, setOperationWarning] = useState("");

  const operationLock = useRef(false);

  // Load knowledge inventory
  useEffect(() => {
    const controller = new AbortController();

    async function loadSources() {
      setLoading(true);
      setError("");

      try {
        const response = await fetch(
          `${apiBaseUrl}/api/sources`,
          { signal: controller.signal }
        );

        if (!response.ok) {
          throw new Error("Unable to load knowledge sources.");
        }

        const data = await response.json();

        if (!controller.signal.aborted) {
          setInventory(data);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(
            err.message || "Unable to connect to the backend."
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadSources();

    return () => controller.abort();
  }, [apiBaseUrl, refreshKey, refreshCount]);

  const sources = inventory?.sources || [];

  const filteredSources = sources.filter((item) => {
    const matchesSearch = item.source
      .toLowerCase()
      .includes(search.trim().toLowerCase());

    const matchesFilter =
      filter === "all" ||
      (filter === "documents" &&
        DOCUMENT_TYPES.includes(item.source_type)) ||
      (filter === "websites" &&
        item.source_type === "website");

    return matchesSearch && matchesFilter;
  });

  // Open confirmation panel
  function openAction(action, item) {
    if (operationLock.current) {
      return;
    }

    setSelectedAction({ action, item });
    setReplacementFile(null);
    setOperationError("");
    setOperationSuccess("");
    setOperationWarning("");
  }

  // Cancel before sending an API request
  function cancelAction() {
    if (operationLock.current) {
      return;
    }

    setSelectedAction(null);
    setReplacementFile(null);
    setOperationError("");
  }

  // Validate selected replacement file
  function handleReplacementFile(event) {
    const file = event.target.files?.[0];

    setReplacementFile(null);
    setOperationError("");

    if (!file || !selectedAction) {
      return;
    }

    if (file.name !== selectedAction.item.source) {
      setOperationError(
        `The replacement file must be named "${selectedAction.item.source}".`
      );

      event.target.value = "";
      return;
    }

    if (file.size === 0) {
      setOperationError("The replacement file is empty.");
      event.target.value = "";
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      setOperationError("Maximum file size is 10 MB.");
      event.target.value = "";
      return;
    }

    setReplacementFile(file);
  }

  // Execute the selected management operation
  async function executeAction() {
    if (!selectedAction || operationLock.current) {
      return;
    }

    const { action, item } = selectedAction;
    const isWebsite = item.source_type === "website";

    if (action === "replace" && !replacementFile) {
      setOperationError("Please select a replacement file.");
      return;
    }

    operationLock.current = true;
    setOperationLoading(true);
    setOperationError("");
    setOperationSuccess("");
    setOperationWarning("");

    try {
      let url;
      let options;

      const query = new URLSearchParams({
        source: item.source,
      }).toString();

      if (action === "delete") {
        const sourceType = isWebsite
          ? "website"
          : "document";

        url =
          `${apiBaseUrl}/api/sources/${sourceType}?${query}`;

        options = {
          method: "DELETE",
        };
      } else if (action === "replace") {
        const formData = new FormData();

        formData.append("file", replacementFile);

        url =
          `${apiBaseUrl}/api/sources/document?${query}`;

        options = {
          method: "PUT",
          body: formData,
        };
      } else if (action === "reindex") {
        url =
          `${apiBaseUrl}/api/sources/website/reindex`;

        options = {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            url: item.source,
          }),
        };
      } else {
        throw new Error("Unsupported knowledge operation.");
      }

      const response = await fetch(url, options);

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : `Operation failed (HTTP ${response.status}).`
        );
      }

      if (
        data.cleanup_pending ||
        data.status === "partial_success"
      ) {
        setOperationWarning(
          data.message ||
            "Operation completed, but file cleanup is pending."
        );
      } else {
        setOperationSuccess(
          data.message || "Operation completed successfully."
        );
      }

      setSelectedAction(null);
      setReplacementFile(null);

    } catch (err) {
      setOperationError(
        err.message || "Unable to complete the operation."
      );
    } finally {
      // Refresh even after an error because a failed response
      // does not always guarantee that no changes occurred.
      setRefreshCount((previous) => previous + 1);

      try {
        await onKnowledgeChange?.();
      } catch {
        setOperationWarning(
          "Unable to refresh backend statistics. Please refresh manually."
        );
      } finally {
        operationLock.current = false;
        setOperationLoading(false);
      }
    }
  }

  const actionTitle = {
    delete: "Delete Knowledge Source",
    replace: "Replace Document",
    reindex: "Re-index Website",
  };

  return (
    <section className="knowledge-management">
      <div className="knowledge-heading">
        <div>
          <h2>Knowledge Base</h2>
          <p>View and manage your indexed knowledge.</p>
        </div>

        <button
          type="button"
          className="secondary-button"
          disabled={operationLoading}
          onClick={() => {
            if (isOpen) {
              cancelAction();
            }

            setIsOpen((previous) => !previous);
          }}
          aria-expanded={isOpen}
          aria-controls="knowledge-content"
        >
          {isOpen ? "Hide Sources" : "View Sources"}
        </button>
      </div>

      <div className="knowledge-stats">
        <div className="knowledge-stat">
          <strong>{inventory?.total_documents ?? "—"}</strong>
          <span>Documents</span>
        </div>

        <div className="knowledge-stat">
          <strong>{inventory?.total_websites ?? "—"}</strong>
          <span>Websites</span>
        </div>

        <div className="knowledge-stat">
          <strong>{inventory?.total_chunks ?? "—"}</strong>
          <span>Chunks</span>
        </div>
      </div>

      {operationSuccess && (
        <div className="upload-success" role="status">
          {operationSuccess}
        </div>
      )}

      {operationWarning && (
        <div className="knowledge-warning" role="alert">
          {operationWarning}
        </div>
      )}

      {isOpen && (
        <div id="knowledge-content">
          <div className="knowledge-toolbar">
            <input
              type="search"
              placeholder="Search knowledge sources..."
              aria-label="Search knowledge sources"
              value={search}
              disabled={operationLoading}
              onChange={(event) =>
                setSearch(event.target.value)
              }
            />

            <button
              type="button"
              className="secondary-button"
              disabled={loading || operationLoading}
              onClick={() =>
                setRefreshCount((previous) => previous + 1)
              }
            >
              {loading ? "Loading..." : "Refresh"}
            </button>
          </div>

          <div className="knowledge-filters">
            {[
              ["all", "All Sources"],
              ["documents", "Documents"],
              ["websites", "Websites"],
            ].map(([value, label]) => (
              <button
                key={value}
                type="button"
                className={`knowledge-filter ${
                  filter === value ? "active" : ""
                }`}
                aria-pressed={filter === value}
                disabled={operationLoading}
                onClick={() => setFilter(value)}
              >
                {label}
              </button>
            ))}
          </div>

          {loading && (
            <p className="knowledge-notice" role="status">
              Loading knowledge sources...
            </p>
          )}

          {error && (
            <div className="upload-error" role="alert">
              {error}
            </div>
          )}

          {!loading && !error && (
            <>
              <div className="knowledge-list">
                {filteredSources.map((item) => {
                  const isWebsite =
                    item.source_type === "website";

                  const isDocument =
                    DOCUMENT_TYPES.includes(item.source_type);

                  return (
                    <div
                      className="knowledge-source"
                      key={item.source}
                    >
                      <span
                        className={`knowledge-type ${item.source_type}`}
                      >
                        {item.source_type.toUpperCase()}
                      </span>

                      <div className="knowledge-source-info">
                        <strong>{item.source}</strong>

                        <span>
                          {item.chunk_count}{" "}
                          {item.chunk_count === 1
                            ? "chunk"
                            : "chunks"}
                        </span>
                      </div>

                      {(isDocument || isWebsite) && (
                        <div className="knowledge-actions">
                          <button
                            type="button"
                            className="knowledge-action-button"
                            disabled={
                              operationLoading ||
                              Boolean(selectedAction)
                            }
                            onClick={() =>
                              openAction(
                                isWebsite
                                  ? "reindex"
                                  : "replace",
                                item
                              )
                            }
                          >
                            {isWebsite
                              ? "Re-index"
                              : "Replace"}
                          </button>

                          <button
                            type="button"
                            className="knowledge-delete-button"
                            disabled={
                              operationLoading ||
                              Boolean(selectedAction)
                            }
                            onClick={() =>
                              openAction("delete", item)
                            }
                          >
                            Delete
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}

                {filteredSources.length === 0 && (
                  <p className="knowledge-notice">
                    No matching knowledge sources found.
                  </p>
                )}
              </div>

              <p className="knowledge-count">
                Showing {filteredSources.length} of{" "}
                {sources.length} sources
              </p>
            </>
          )}

          {selectedAction && (
            <div
              className="knowledge-confirmation"
              role="region"
              aria-label="Confirm knowledge operation"
              aria-busy={operationLoading}
            >
              <h3>
                {actionTitle[selectedAction.action]}
              </h3>

              <p className="knowledge-selected-source">
                {selectedAction.item.source}
              </p>

              {selectedAction.action === "delete" && (
                <p>
                  This will permanently remove{" "}
                  {selectedAction.item.chunk_count} indexed
                  chunk(s) belonging to this source.
                  {selectedAction.item.source_type !==
                    "website" &&
                    " The uploaded file will also be removed if present."}
                  {" "}This action cannot be undone from
                  the application.
                </p>
              )}

              {selectedAction.action === "replace" && (
                <>
                  <p>
                    Select an updated document with exactly
                    the same filename. Existing indexed
                    content will be replaced.
                  </p>

                  <input
                    type="file"
                    className="upload-input"
                    accept=".pdf,.txt,.docx,.csv"
                    aria-label="Select replacement document"
                    disabled={operationLoading}
                    onChange={handleReplacementFile}
                  />

                  {replacementFile && (
                    <p className="selected-file">
                      Selected: {replacementFile.name}
                      {" · "}
                      {(replacementFile.size / 1024).toFixed(2)}
                      {" KB"}
                    </p>
                  )}
                </>
              )}

              {selectedAction.action === "reindex" && (
                <p>
                  Fetch the latest content from this website
                  and replace its existing indexed knowledge.
                  This requires an internet connection.
                </p>
              )}

              {operationError && (
                <div className="upload-error" role="alert">
                  {operationError}
                </div>
              )}

              {operationLoading && (
                <div className="knowledge-operation-loading"
                  role="status">
                  <span className="spinner" />
                  Processing knowledge operation...
                </div>
              )}

              <div className="knowledge-confirmation-actions">
                <button
                  type="button"
                  className="secondary-button"
                  disabled={operationLoading}
                  onClick={cancelAction}
                >
                  Cancel
                </button>

                <button
                  type="button"
                  className={
                    selectedAction.action === "delete"
                      ? "knowledge-danger-button"
                      : "knowledge-primary-button"
                  }
                  disabled={
                    operationLoading ||
                    loading ||
                    Boolean(error) ||
                    (selectedAction.action === "replace" &&
                      !replacementFile)
                  }
                  onClick={executeAction}
                >
                  {operationLoading
                    ? "Processing..."
                    : selectedAction.action === "delete"
                      ? "Confirm Delete"
                      : selectedAction.action === "replace"
                        ? "Confirm Replace"
                        : "Confirm Re-index"}
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {!isOpen && error && (
        <p className="upload-error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

export default KnowledgeManagement;
