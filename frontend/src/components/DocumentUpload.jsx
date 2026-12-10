
import { useRef, useState } from "react";

const MAX_FILE_SIZE = 10 * 1024 * 1024;
const MAX_FILES = 10;

const ALLOWED_EXTENSIONS = [
  ".pdf",
  ".txt",
  ".docx",
  ".csv",
];

function formatFileSize(bytes) {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(2)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function getFileExtension(filename) {
  return filename.split(".").pop().toUpperCase();
}

function validateFile(file) {
  const filename = file.name.toLowerCase();

  const isSupported = ALLOWED_EXTENSIONS.some(
    (extension) => filename.endsWith(extension)
  );

  if (!isSupported) {
    return "Only PDF, TXT, DOCX and CSV files are supported.";
  }

  if (file.size === 0) {
    return "The selected file is empty.";
  }

  if (file.size > MAX_FILE_SIZE) {
    return "Maximum file size is 10 MB.";
  }

  return "";
}

function DocumentUpload({
  apiBaseUrl,
  onUploadSuccess,
}) {
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [results, setResults] = useState([]);
  const [selectionErrors, setSelectionErrors] = useState([]);
  const [refreshWarning, setRefreshWarning] = useState("");

  const fileInputRef = useRef(null);
  const nextId = useRef(1);
  const batchLock = useRef(false);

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

  const totalSelectedSize = selectedFiles.reduce(
    (total, item) => total + item.file.size,
    0
  );

  const progress =
    results.length > 0
      ? Math.round(
          (completedCount / results.length) * 100
        )
      : 0;

  function handleFileChange(event) {
    if (batchLock.current) return;

    const incomingFiles = Array.from(
      event.target.files || []
    );

    if (incomingFiles.length === 0) return;

    const errors = [];
    const acceptedFiles = [...selectedFiles];

    const seenNames = new Set(
      selectedFiles.map(
        (item) => item.file.name.toLowerCase()
      )
    );

    for (const file of incomingFiles) {
      const validationError = validateFile(file);

      if (validationError) {
        errors.push({
          id: nextId.current++,
          filename: file.name,
          message: validationError,
        });

        continue;
      }

      const normalizedName = file.name.toLowerCase();

      if (seenNames.has(normalizedName)) {
        errors.push({
          id: nextId.current++,
          filename: file.name,
          message: "Duplicate filename in this batch.",
        });

        continue;
      }

      if (acceptedFiles.length >= MAX_FILES) {
        errors.push({
          id: nextId.current++,
          filename: file.name,
          message: `Maximum ${MAX_FILES} files per batch.`,
        });

        continue;
      }

      seenNames.add(normalizedName);

      acceptedFiles.push({
        id: nextId.current++,
        file,
      });
    }

    setSelectedFiles(acceptedFiles);
    setSelectionErrors(errors);
    setResults([]);
    setRefreshWarning("");

    // Reset the native input so the same file
    // can be selected again after removal.
    event.target.value = "";
  }

  function removeFile(id) {
    if (batchLock.current) return;

    setSelectedFiles((previous) =>
      previous.filter((item) => item.id !== id)
    );
  }

  function clearSelection() {
    if (batchLock.current) return;

    setSelectedFiles([]);
    setSelectionErrors([]);
    setResults([]);
    setRefreshWarning("");

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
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

  async function handleUpload(event) {
    event.preventDefault();

    if (
      batchLock.current ||
      selectedFiles.length === 0
    ) {
      return;
    }

    batchLock.current = true;

    setUploading(true);
    setRefreshWarning("");

    const batch = [...selectedFiles];

    const initialResults = batch.map((item) => ({
      id: item.id,
      filename: item.file.name,
      size: item.file.size,
      status: "pending",
      message: "Waiting to be processed.",
      chunks: 0,
    }));

    setResults(initialResults);

    const successfulIds = new Set();

    try {
      for (const item of batch) {
        updateResult(item.id, {
          status: "processing",
          message: "Uploading and indexing document...",
        });

        try {
          const formData = new FormData();

          formData.append("file", item.file);

          const response = await fetch(
            `${apiBaseUrl}/api/upload`,
            {
              method: "POST",
              body: formData,
            }
          );

          const data = await response
            .json()
            .catch(() => ({}));

          if (!response.ok) {
            throw new Error(
              typeof data.detail === "string"
                ? data.detail
                : `Document upload failed (HTTP ${response.status}).`
            );
          }

          const chunks = data.chunks_processed;

          if (
            !Number.isInteger(chunks) ||
            chunks < 0
          ) {
            throw new Error(
              "Unexpected server response. Check the knowledge inventory before retrying."
            );
          }

          successfulIds.add(item.id);

          updateResult(item.id, {
            status: "success",
            message:
              `Uploaded successfully. ${chunks} chunk(s) indexed.`,
            chunks,
          });
        } catch (err) {
          updateResult(item.id, {
            status: "failed",
            message:
              err.message ||
              "Unable to upload the document.",
            chunks: 0,
          });
        }
      }
    } finally {
      // Keep unsuccessful files available for retry.
      setSelectedFiles((previous) =>
        previous.filter(
          (item) => !successfulIds.has(item.id)
        )
      );

      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }

      try {
        // Refresh the knowledge inventory once.
        await onUploadSuccess?.();
      } catch {
        setRefreshWarning(
          "Unable to refresh inventory. Please refresh it manually."
        );
      } finally {
        batchLock.current = false;
        setUploading(false);
      }
    }
  }

  return (
    <section className="document-upload">
      <div className="upload-heading">
        <h2>Upload documents</h2>

        <p>
          Select one or more documents to extract
          and index their content.
        </p>
      </div>

      <form
        className="upload-form upload-batch-form"
        onSubmit={handleUpload}
      >
        <div className="upload-picker">
          <label htmlFor="batch-document-input">
            Choose documents
          </label>

          <input
            id="batch-document-input"
            ref={fileInputRef}
            type="file"
            aria-label="Choose multiple documents"
            accept=".pdf,.txt,.docx,.csv"
            multiple
            onChange={handleFileChange}
            disabled={
              uploading ||
              selectedFiles.length >= MAX_FILES
            }
            className="upload-input"
          />

          <p>
            PDF, TXT, DOCX, CSV · Maximum 10 MB per file
          </p>
        </div>

        {selectedFiles.length > 0 && (
          <div className="upload-selected-section">
            <div className="upload-list-heading">
              <strong>Selected documents</strong>

              <span>
                {selectedFiles.length} file(s)
              </span>
            </div>

            <div className="upload-file-list">
              {selectedFiles.map((item) => (
                <div
                  className="upload-file-item"
                  key={item.id}
                >
                  <div
                    className={
                      `upload-file-type ${
                        getFileExtension(
                          item.file.name
                        ).toLowerCase()
                      }`
                    }
                  >
                    {getFileExtension(item.file.name)}
                  </div>

                  <div className="upload-file-details">
                    <strong>{item.file.name}</strong>

                    <span>
                      {formatFileSize(item.file.size)}
                    </span>
                  </div>

                  <button
                    type="button"
                    className="upload-remove-button"
                    onClick={() => removeFile(item.id)}
                    disabled={uploading}
                    aria-label={`Remove ${item.file.name}`}
                  >
                    Remove
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="upload-batch-info">
          <span>
            {selectedFiles.length} of {MAX_FILES} files
          </span>

          <span>
            Total size: {formatFileSize(totalSelectedSize)}
          </span>
        </div>

        <div className="upload-batch-actions">
          <button
            type="submit"
            className="upload-button"
            disabled={
              uploading ||
              selectedFiles.length === 0
            }
          >
            {uploading
              ? "Uploading & Indexing..."
              : `Upload & Index (${selectedFiles.length})`}
          </button>

          <button
            type="button"
            className="upload-clear-button"
            onClick={clearSelection}
            disabled={uploading}
          >
            Clear
          </button>
        </div>
      </form>

      {selectionErrors.length > 0 && (
        <div className="upload-error" role="alert">
          <strong>
            {selectionErrors.length} file(s) rejected
            during selection
          </strong>

          <ul className="upload-error-list">
            {selectionErrors.map((item) => (
              <li key={item.id}>
                <strong>{item.filename}:</strong>{" "}
                {item.message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {refreshWarning && (
        <p className="upload-error" role="alert">
          {refreshWarning}
        </p>
      )}

      {results.length > 0 && (
        <div
          className="website-batch-results"
          aria-live="polite"
        >
          <div className="website-progress-heading">
            <strong>
              {uploading
                ? "Batch progress"
                : "Batch completed"}
            </strong>

            <span>{progress}%</span>
          </div>

          <progress
            className="website-progress-track"
            value={completedCount}
            max={results.length}
            aria-label="Document batch progress"
          />

          <p className="website-progress-caption">
            {completedCount} of {results.length}
            {" "}documents processed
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
                  <strong>{item.filename}</strong>

                  <span>
                    {formatFileSize(item.size)}
                  </span>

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

          {!uploading && (
            <div
              className={
                failedCount === 0
                  ? "upload-success"
                  : "website-batch-notice"
              }
              role="status"
            >
              {failedCount === 0
                ? "All submitted documents indexed successfully."
                : successCount === 0
                  ? "No documents were confirmed as indexed. Review the errors above."
                  : "Batch completed with some failures. Successful documents have been indexed."}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export default DocumentUpload;
