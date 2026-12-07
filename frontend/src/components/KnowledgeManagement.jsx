
import { useEffect, useState } from "react";

function KnowledgeManagement({ apiBaseUrl, refreshKey }) {
  const [inventory, setInventory] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [isOpen, setIsOpen] = useState(false);
  const [refreshCount, setRefreshCount] = useState(0);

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

  const documentTypes = ["pdf", "txt", "docx", "csv"];

  const filteredSources = sources.filter((item) => {
    const matchesSearch = item.source
      .toLowerCase()
      .includes(search.trim().toLowerCase());

    const matchesFilter =
      filter === "all" ||
      (filter === "documents" &&
        documentTypes.includes(item.source_type)) ||
      (filter === "websites" &&
        item.source_type === "website");

    return matchesSearch && matchesFilter;
  });

  return (
    <section className="knowledge-management">
      <div className="knowledge-heading">
        <div>
          <h2>Knowledge Base</h2>
          <p>View your indexed documents and websites.</p>
        </div>

        <button
          type="button"
          className="secondary-button"
          onClick={() => setIsOpen((previous) => !previous)}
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

      {isOpen && (
        <div id="knowledge-content">
          <div className="knowledge-toolbar">
            <input
              type="search"
              placeholder="Search knowledge sources..."
              aria-label="Search knowledge sources"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />

            <button
              type="button"
              className="secondary-button"
              disabled={loading}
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
                {filteredSources.map((item) => (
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
                        {item.chunk_count === 1 ? "chunk" : "chunks"}
                      </span>
                    </div>
                  </div>
                ))}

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
