
import { useState } from "react";

const API_BASE_URL = "http://127.0.0.1:8000";

function WebsiteIngestion({ onSuccess }) {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const handleIngest = async (event) => {
    event.preventDefault();

    setError("");
    setSuccess("");

    const cleanUrl = url.trim();

    if (!cleanUrl) {
      setError("Please enter a website URL.");
      return;
    }

    try {
      const parsedUrl = new URL(cleanUrl);

      if (
        parsedUrl.protocol !== "http:" &&
        parsedUrl.protocol !== "https:"
      ) {
        throw new Error("Invalid protocol");
      }
    } catch {
      setError("Please enter a valid HTTP or HTTPS URL.");
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/ingest-url`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            url: cleanUrl,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Website ingestion failed."
        );
      }

      setSuccess(
        `Website indexed successfully. ` +
        `${data.chunks_processed} chunk(s) indexed.`
      );

      setUrl("");

      if (onSuccess) {
        onSuccess();
      }
    } catch (err) {
      setError(
        err.message || "Unable to index website."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="website-ingestion">
      <h2>Add website knowledge</h2>

      <p className="website-description">
        Enter an approved public webpage URL
        to extract and index its content.
      </p>

      <form
        className="website-form"
        onSubmit={handleIngest}
      >
        <input
          type="url"
          aria-label="Website URL"
          placeholder="https://example.com/"
          value={url}
          onChange={(event) =>
            setUrl(event.target.value)
          }
          disabled={loading}
          required
          maxLength={2048}
        />

        <button
          type="submit"
          disabled={loading || !url.trim()}
        >
          {loading
            ? "Indexing..."
            : "Fetch & Index"}
        </button>
      </form>

      {error && (
        <div className="website-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div
          className="website-success"
          role="status"
        >
          {success}
        </div>
      )}
    </section>
  );
}

export default WebsiteIngestion;
