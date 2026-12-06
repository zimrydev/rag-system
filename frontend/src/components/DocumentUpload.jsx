
import { useRef, useState } from "react";

const MAX_FILE_SIZE = 10 * 1024 * 1024;

function DocumentUpload({ apiBaseUrl, onUploadSuccess }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const fileInputRef = useRef(null);

  function handleFileChange(event) {
    const file = event.target.files?.[0];

    setError("");
    setSuccess("");
    setSelectedFile(null);

    if (!file) return;

    const filename = file.name.toLowerCase();

    const allowedExtensions = [
    ".pdf",
    ".txt",
    ".docx",
    ".csv",
    ];

    const isSupported = allowedExtensions.some(
    (extension) => filename.endsWith(extension)
    );

    if (!isSupported) {
    setError(
        "Only PDF, TXT, DOCX and CSV files are supported."
    );

    event.target.value = "";

    return;
    }

    if (file.size > MAX_FILE_SIZE) {
      setError("Maximum file size is 10 MB.");
      event.target.value = "";
      return;
    }

    if (file.size === 0) {
      setError("The selected file is empty.");
      event.target.value = "";
      return;
    }

    setSelectedFile(file);
  }

  async function handleUpload(event) {
    event.preventDefault();

    if (!selectedFile || uploading) return;

    setUploading(true);
    setError("");
    setSuccess("");

    try {
      const formData = new FormData();

      formData.append("file", selectedFile);

      const response = await fetch(
        `${apiBaseUrl}/api/upload`,
        {
          method: "POST",
          body: formData,
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Document upload failed."
        );
      }

      setSuccess(
        `${data.filename} uploaded successfully. ` +
        `${data.chunks_processed} chunk(s) indexed.`
      );

      setSelectedFile(null);

      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }

      if (onUploadSuccess) {
        try {
          await onUploadSuccess();
        } catch {
          setSuccess(
            "Document uploaded successfully. " +
            "Please refresh the chunk count manually."
          );
        }
      }
    } catch (err) {
      setError(
        err.message || "Unable to upload the document."
      );
    } finally {
      setUploading(false);
    }
  }

  return (
    <section className="document-upload">
      <div className="upload-heading">
        <h2>Upload a document</h2>

        <p>
        Supported formats: PDF, TXT, DOCX, CSV · Maximum 10 MB
        </p>
      </div>

      <form
        className="upload-form"
        onSubmit={handleUpload}
      >
        <input
          ref={fileInputRef}
          type="file"
          aria-label="Choose a document"
          accept=".pdf,.txt,.docx,.csv"
          onChange={handleFileChange}
          disabled={uploading}
          className="upload-input"
        />

        <button
          type="submit"
          className="upload-button"
          disabled={!selectedFile || uploading}
        >
          {uploading
            ? "Uploading & Indexing..."
            : "Upload & Index"}
        </button>
      </form>

      {selectedFile && (
        <p className="selected-file">
          Selected: {selectedFile.name} (
          {(selectedFile.size / 1024).toFixed(2)} KB)
        </p>
      )}

      {uploading && (
        <p className="upload-loading" role="status">
          Processing document. Please wait...
        </p>
      )}

      {error && (
        <p className="upload-error" role="alert">
          {error}
        </p>
      )}

      {success && (
        <p className="upload-success" role="status">
          {success}
        </p>
      )}
    </section>
  );
}

export default DocumentUpload;
