
import { useState } from "react";
import "./ChatHistory.css";


function formatSessionDate(value) {
  if (!value) {
    return "";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "";
  }

  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}


function ChatHistory({
  sessions = [],
  activeSessionId = null,
  loading = false,
  disabled = false,
  error = "",
  onNewChat,
  onSelectSession,
  onRenameSession,
  onDeleteSession,
  onRefresh,
}) {
  const [search, setSearch] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [deletingId, setDeletingId] = useState(null);
  const [actionError, setActionError] = useState("");
  const [actionPending, setActionPending] = useState(false);

  const busy = loading || disabled || actionPending;

  const filteredSessions = sessions.filter((session) =>
    session.title
      .toLowerCase()
      .includes(search.trim().toLowerCase())
  );

  const deletingSession = sessions.find(
    (session) => session.id === deletingId
  );


  function startRename(session) {
    setDeletingId(null);
    setActionError("");
    setEditingId(session.id);
    setEditingTitle(session.title);
  }


  function cancelRename() {
    setEditingId(null);
    setEditingTitle("");
    setActionError("");
  }


  async function handleRename(event) {
    event.preventDefault();

    const title = editingTitle.trim();

    if (!title || busy || !editingId) {
      return;
    }

    setActionError("");
    setActionPending(true);

    try {
      await onRenameSession(editingId, title);

      cancelRename();
    } catch (err) {
      setActionError(
        err.message || "Unable to rename conversation."
      );
    } finally {
      setActionPending(false);
    }
  }


  function startDelete(sessionId) {
    cancelRename();
    setDeletingId(sessionId);
  }


  function cancelDelete() {
    setDeletingId(null);
    setActionError("");
  }


  async function handleDelete() {
    if (!deletingId || busy) {
      return;
    }

    setActionError("");
    setActionPending(true);

    try {
      await onDeleteSession(deletingId);

      cancelDelete();
    } catch (err) {
      setActionError(
        err.message || "Unable to delete conversation."
      );
    } finally {
      setActionPending(false);
    }
  }


  return (
    <aside
      className="chat-history"
      aria-label="Conversation history"
    >
      <div className="history-heading">
        <h2>Chat history</h2>

        <button
          type="button"
          className="history-refresh-button"
          onClick={onRefresh}
          disabled={busy}
          aria-label="Refresh conversations"
          title="Refresh conversations"
        >
          Refresh
        </button>
      </div>

      <button
        type="button"
        className="history-new-button"
        onClick={onNewChat}
        disabled={busy}
      >
        + New Chat
      </button>

      <input
        type="search"
        className="history-search"
        placeholder="Search conversations..."
        aria-label="Search conversations"
        value={search}
        onChange={(event) =>
          setSearch(event.target.value)
        }
      />

      <div className="history-list-heading">
        <span>Recent conversations</span>

        <span>{sessions.length}</span>
      </div>

      {loading && (
        <div className="history-notice" role="status">
          <span className="spinner" />
          Loading conversations...
        </div>
      )}

      {error && (
        <div className="history-error" role="alert">
          {error}
        </div>
      )}

      <div className="history-list">
        {!loading &&
          !error &&
          filteredSessions.length === 0 && (
            <p className="history-empty">
              {search.trim()
                ? "No matching conversations."
                : "No conversations yet. Start a new chat."}
            </p>
          )}

        {filteredSessions.map((session) => (
          <div
            key={session.id}
            className={`history-item ${
              activeSessionId === session.id
                ? "active"
                : ""
            }`}
          >
            {editingId === session.id ? (
              <form
                className="history-rename-form"
                onSubmit={handleRename}
              >
                <input
                  type="text"
                  value={editingTitle}
                  maxLength={200}
                  aria-label="Conversation title"
                  disabled={busy}
                  onChange={(event) =>
                    setEditingTitle(event.target.value)
                  }
                  autoFocus
                />

                <div className="history-action-row">
                  <button
                    type="submit"
                    className="history-save-button"
                    disabled={
                      busy || !editingTitle.trim()
                    }
                  >
                    Save
                  </button>

                  <button
                    type="button"
                    className="history-cancel-button"
                    onClick={cancelRename}
                    disabled={busy}
                  >
                    Cancel
                  </button>
                </div>
              </form>
            ) : (
              <>
                <button
                  type="button"
                  className="history-select-button"
                  onClick={() =>
                    onSelectSession(session.id)
                  }
                  disabled={busy}
                  aria-current={
                    activeSessionId === session.id
                      ? "true"
                      : undefined
                  }
                  title={session.title}
                >
                  <span className="history-title">
                    {session.title}
                  </span>

                  <span className="history-date">
                    {formatSessionDate(
                      session.updated_at
                    )}
                  </span>
                </button>

                <div className="history-action-row">
                  <button
                    type="button"
                    className="history-rename-button"
                    disabled={busy}
                    onClick={() =>
                      startRename(session)
                    }
                    aria-label={`Rename ${session.title}`}
                  >
                    Rename
                  </button>

                  <button
                    type="button"
                    className="history-delete-button"
                    disabled={busy}
                    onClick={() =>
                      startDelete(session.id)
                    }
                    aria-label={`Delete ${session.title}`}
                  >
                    Delete
                  </button>
                </div>
              </>
            )}
          </div>
        ))}
      </div>

      {deletingSession && (
        <section
          className="history-confirmation"
          aria-label="Confirm conversation deletion"
        >
          <h3>Delete conversation?</h3>

          <strong>{deletingSession.title}</strong>

          <p>
            All messages and saved evidence in this
            conversation will be permanently deleted.
            Your indexed documents and websites will
            not be affected.
          </p>

          <div className="history-action-row">
            <button
              type="button"
              className="history-cancel-button"
              onClick={cancelDelete}
              disabled={busy}
            >
              Cancel
            </button>

            <button
              type="button"
              className="history-danger-button"
              onClick={handleDelete}
              disabled={busy}
            >
              {actionPending ? "Deleting..." : "Delete"}
            </button>
          </div>
        </section>
      )}

      {actionError && (
        <div className="history-error" role="alert">
          {actionError}
        </div>
      )}

      <div className="history-footer">
        Conversations saved in PostgreSQL
      </div>
    </aside>
  );
}


export default ChatHistory;
