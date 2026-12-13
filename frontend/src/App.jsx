
import { useEffect, useRef, useState } from "react";
import "./App.css";
import DocumentUpload from "./components/DocumentUpload";
import WebsiteIngestion from "./components/WebsiteIngestion";
import KnowledgeManagement from "./components/KnowledgeManagement";
import SourceLink from "./components/SourceLink";
import ChatHistory from "./components/ChatHistory";

import {
  API_URL,
  listSessions,
  createSession,
  getSession,
  renameSession,
  deleteSession,
  streamChatMessage,
  normalizeMessages,
} from "./services/chatApi";

const ACTIVE_SESSION_KEY = "rag.activeSessionId";
function readActiveSessionId() {
  try {
    return localStorage.getItem(ACTIVE_SESSION_KEY);
  } catch {
    return null;
  }
}

function storeActiveSessionId(sessionId) {
  try {
    if (sessionId) {
      localStorage.setItem(
        ACTIVE_SESSION_KEY,
        sessionId
      );
    } else {
      localStorage.removeItem(ACTIVE_SESSION_KEY);
    }
  } catch {
    // Chat remains usable when storage is unavailable.
  }
}

function isWebsiteSource(source) {
  try {
    const url = new URL(source);

    return (
      url.protocol === "https:" ||
      url.protocol === "http:"
    );
  } catch {
    return false;
  }
}

function getSourceLocation(source) {
  const filename = source.source.toLowerCase();

  if (isWebsiteSource(source.source)) {
    return "Webpage";
  }

  if (filename.endsWith(".csv")) {
    return `Data row ${source.page}`;
  }

  if (filename.endsWith(".docx")) {
    return "Document text";
  }

  return `Page ${source.page}`;
}

function App() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [connected, setConnected] = useState(false);
  const [chunkCount, setChunkCount] = useState(0);
  const [knowledgeRefreshKey, setKnowledgeRefreshKey] = useState(0);
  const [chatMode, setChatMode] = useState("auto");

// Conversation history state
const [sessions, setSessions] = useState([]);
const [activeSessionId, setActiveSessionId] =
  useState(null);

const [historyLoading, setHistoryLoading] =
  useState(true);

const [historyError, setHistoryError] =
  useState("");

const [sessionBusy, setSessionBusy] =
  useState(false);

const messagesEndRef = useRef(null);
const operationRef = useRef(false);

  useEffect(() => {
  checkBackend();

  let cancelled = false;

  async function initializeHistory() {
    setHistoryLoading(true);
    setHistoryError("");

    try {
      const savedSessions = await listSessions();

      if (cancelled) {
        return;
      }

      setSessions(savedSessions);

      const storedId = readActiveSessionId();

      const selectedSession = savedSessions.find(
        (session) => session.id === storedId
      );

      if (!selectedSession) {
        storeActiveSessionId(null);
        return;
      }

      const details = await getSession(
        selectedSession.id
      );

      if (cancelled) {
        return;
      }

      setActiveSessionId(details.id);

      setMessages(
        normalizeMessages(details.messages)
      );
    } catch (err) {
      if (!cancelled) {
        setHistoryError(
          err.message ||
            "Unable to load conversation history."
        );
      }
    } finally {
      if (!cancelled) {
        setHistoryLoading(false);
      }
    }
  }

  initializeHistory();

  return () => {
    cancelled = true;
  };
}, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, loading]);

  async function checkBackend() {
    try {
      const response = await fetch(`${API_URL}/api/stats`);

      if (!response.ok) {
        throw new Error("Backend unavailable.");
      }

      const data = await response.json();

      setChunkCount(data.stored_chunks);
      setConnected(true);
      setKnowledgeRefreshKey((previous) => previous + 1);
    } catch {
      setConnected(false);
    }
  }

async function refreshSessions() {
  try {
    const data = await listSessions();

    setSessions(data);
    setHistoryError("");

    return data;
  } catch (err) {
    setHistoryError(
      err.message ||
        "Unable to refresh conversations."
    );

    return null;
  }
}


function beginSessionOperation() {
  if (
    operationRef.current ||
    historyLoading ||
    loading
  ) {
    return false;
  }

  operationRef.current = true;
  setSessionBusy(true);

  return true;
}


function endSessionOperation() {
  operationRef.current = false;
  setSessionBusy(false);
}


function activateSession(sessionId, nextMessages = []) {
  setActiveSessionId(sessionId);
  storeActiveSessionId(sessionId);

  setMessages(nextMessages);
  setQuestion("");
  setError("");
}


async function handleNewChat() {
  if (!beginSessionOperation()) {
    return;
  }

  try {
    setHistoryError("");

    const session = await createSession();

    activateSession(session.id);

    setSessions((previous) => [
      session,
      ...previous.filter(
        (item) => item.id !== session.id
      ),
    ]);

    await refreshSessions();
  } catch (err) {
    setHistoryError(
      err.message || "Unable to create conversation."
    );
  } finally {
    endSessionOperation();
  }
}


async function handleSelectSession(sessionId) {
  if (sessionId === activeSessionId) {
    return;
  }

  if (!beginSessionOperation()) {
    return;
  }

  try {
    setHistoryError("");

    const session = await getSession(sessionId);

    activateSession(
      session.id,
      normalizeMessages(session.messages)
    );
  } catch (err) {
    setHistoryError(
      err.message || "Unable to open conversation."
    );

    if (err.status === 404) {
      await refreshSessions();
    }
  } finally {
    endSessionOperation();
  }
}


async function handleRenameSession(sessionId, title) {
  if (!beginSessionOperation()) {
    throw new Error(
      "Another operation is in progress."
    );
  }

  try {
    const updated = await renameSession(
      sessionId,
      title
    );

    setSessions((previous) =>
      previous.map((session) =>
        session.id === sessionId
          ? updated
          : session
      )
    );

    await refreshSessions();
  } finally {
    endSessionOperation();
  }
}


async function handleDeleteSession(sessionId) {
  if (!beginSessionOperation()) {
    throw new Error(
      "Another operation is in progress."
    );
  }

  try {
    await deleteSession(sessionId);

    setSessions((previous) =>
      previous.filter(
        (session) => session.id !== sessionId
      )
    );

    if (activeSessionId === sessionId) {
      activateSession(null);
    }

    await refreshSessions();
  } finally {
    endSessionOperation();
  }
}


async function handleRefreshHistory() {
  if (!beginSessionOperation()) {
    return;
  }

  try {
    await refreshSessions();
  } finally {
    endSessionOperation();
  }
}

async function handleSubmit(event) {
  event.preventDefault();

  const currentQuestion = question.trim();

  if (
    !currentQuestion ||
    loading ||
    historyLoading ||
    sessionBusy ||
    operationRef.current
  ) {
    return;
  }

  operationRef.current = true;

  const previousMessages = messages;

  let sessionId = activeSessionId;
  let streamedAnswer = "";
  let responseType = null;

  setError("");
  setQuestion("");
  setLoading(true);

  const temporaryUser = {
    role: "user",
    content: currentQuestion,
    sources: [],
  };

  function displayStreamingAnswer() {
    setMessages([
      ...previousMessages,
      temporaryUser,
      {
        role: "assistant",
        content: streamedAnswer,
        responseType,
        sources: [],
        streaming: true,
      },
    ]);
  }

  try {
    // Create a session if necessary.
    if (!sessionId) {
      const session = await createSession();

      sessionId = session.id;

      setActiveSessionId(sessionId);
      storeActiveSessionId(sessionId);

      setSessions((previous) => [
        session,
        ...previous,
      ]);
    }

    // Display the user question immediately.
    setMessages([
      ...previousMessages,
      temporaryUser,
    ]);

    // Receive actual AI-generated chunks.
    const data = await streamChatMessage({
      question: currentQuestion,
      sessionId,
      mode: chatMode,
      topK: 3,

      onStart: (type) => {
        responseType = type;
      },

      onToken: (token) => {
        streamedAnswer += token;

        displayStreamingAnswer();
      },
    });

    // Replace temporary messages with saved messages.
    setMessages([
      ...previousMessages,
      {
        id: data.user_message_id,
        role: "user",
        content: currentQuestion,
        sources: [],
      },
      {
        id: data.assistant_message_id,
        role: "assistant",
        content: data.answer,
        sources: data.sources || [],
        responseType:
          data.response_type || "knowledge",
        streaming: false,
      },
    ]);

    // Update automatic conversation title.
    setSessions((previous) =>
      previous.map((session) =>
        session.id === sessionId
          ? {
              ...session,
              title:
                data.session_title ||
                session.title,
            }
          : session
      )
    );

    setConnected(true);

    await refreshSessions();

  } catch (err) {

    // Remove incomplete temporary responses.
    setMessages(previousMessages);
    setQuestion(currentQuestion);

    setError(
      err.message ||
        "Unable to complete the response."
    );

    // Recover saved messages if the connection
    // failed after PostgreSQL committed the answer.
    if (sessionId) {
      try {
        const saved = await getSession(sessionId);

        setMessages(
          normalizeMessages(saved.messages)
        );

        if (
          saved.messages.length >
          previousMessages.length
        ) {
          setQuestion("");
        }
      } catch (recoveryError) {
        if (recoveryError.status === 404) {
          setActiveSessionId(null);
          storeActiveSessionId(null);
          setMessages([]);
        }
      }
    }

    await refreshSessions();
  } finally {
    operationRef.current = false;
    setLoading(false);

    checkBackend();
  }
}

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>RAG Knowledge Assistant</h1>
          <p>
            Local document and website-based AI assistant
          </p>
        </div>

        <button
          className="secondary-button"
          onClick={handleNewChat}
          disabled={
            loading || historyLoading || sessionBusy
          }
        >
          + New Chat
        </button>
      </header>

      <div className="status-bar">
        <span
          className={connected ? "online" : "offline"}
        >
          {connected
            ? "● Backend connected"
            : "● Backend unavailable"}
        </span>

        <span>{chunkCount} indexed chunks</span>

        <button
          className="secondary-button"
          onClick={checkBackend}
        >
          Refresh
        </button>
      </div>
      
      <div className="workspace-layout">
  <ChatHistory
    sessions={sessions}
    activeSessionId={activeSessionId}
    loading={historyLoading}
    disabled={loading || sessionBusy}
    error={historyError}
    onNewChat={handleNewChat}
    onSelectSession={handleSelectSession}
    onRenameSession={handleRenameSession}
    onDeleteSession={handleDeleteSession}
    onRefresh={handleRefreshHistory}
  />

  <section className="workspace-main">

      {/* Document Upload Component */}
      <DocumentUpload
       apiBaseUrl={API_URL}
       onUploadSuccess={checkBackend}
      />
      {/* Website Ingestion Component */}
      <WebsiteIngestion
        onSuccess={checkBackend}
      />
      {/* Knowledge Management Component */}
      <KnowledgeManagement
        apiBaseUrl={API_URL}
        refreshKey={knowledgeRefreshKey}
        onKnowledgeChange={checkBackend}
      />
      <main className="chat-container">
        {messages.length === 0 && (
          <div className="welcome">
            <h2>Welcome to your knowledge assistant</h2>
            <p>
             Ask a question about your indexed documents and websites.
            </p>

            <div className="suggestions">
              {[
                "What is the monthly rental?",
                "What is the maximum download speed?",
                "What is the customer support reference code?",
                "What is the minimum contract period?",
              ].map((item) => (
                <button
                  key={item}
                  onClick={() => setQuestion(item)}
                >
                  {item}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message, index) => (
          <div
            className={`message-row ${message.role}`}
            key={message.id || `temporary-${index}`}
          >
            <div className="message">
                {message.role === "assistant" && message.responseType && (
                  <div
                    className={`response-type ${message.responseType}`}
                  >
                    {message.responseType === "knowledge"
                      ? "Knowledge response"
                      : "General AI response"}
                  </div>
                )}
              <div className="message-content">
                {message.content}

                {message.streaming && (
                  <span
                    className="streaming-cursor"
                    aria-hidden="true"
                  >
                    ▍
                  </span>
                )}
              </div>

              {message.sources?.length > 0 && (
                <div className="sources">
                  <h4>Retrieved sources</h4>

                  {message.sources.map((source) => (
                    <div
                      className="source-card"
                      key={source.source_id}
                    >
                      <div className="source-heading">
                        <strong>
                          [{source.source_id}] {source.source}
                        </strong>

                        <span className="source-location">
                          {getSourceLocation(source)}
                        </span>
                      </div>

                      <SourceLink
                        source={source}
                        apiBaseUrl={API_URL}
                      />

                      <details className="source-evidence">
                        <summary>
                          View retrieved evidence
                        </summary>

                        <div className="source-meta">
                          Chunk {source.chunk_index}
                          {" · "}Distance: {source.distance}
                        </div>

                        <p>{source.text}</p>
                      </details>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}


        {loading && !messages.some(
          (message) => message.streaming
        ) && (
          <div className="message-row assistant">
            <div className="message loading">
              <span className="spinner" />
              Retrieving documents and generating answer...
            </div>
          </div>
        )}

        {error && (
          <div className="error-message">
            {error}
          </div>
        )}

        <div ref={messagesEndRef} />
      </main>

      <div className="chat-mode-selector">
        <span className="chat-mode-label">Chat mode</span>

        <div className="chat-mode-options">
          <button
            type="button"
            className={`mode-button ${
              chatMode === "auto" ? "active" : ""
            }`}
            onClick={() => setChatMode("auto")}
            disabled={
              loading || historyLoading || sessionBusy
            }
            aria-pressed={chatMode === "auto"}
          >
            Auto
          </button>

          <button
            type="button"
            className={`mode-button ${
              chatMode === "knowledge" ? "active" : ""
            }`}
            onClick={() => setChatMode("knowledge")}
            disabled={
              loading || historyLoading || sessionBusy
            }
            aria-pressed={chatMode === "knowledge"}
          >
            Knowledge
          </button>

          <button
            type="button"
            className={`mode-button ${
              chatMode === "general" ? "active" : ""
            }`}
            onClick={() => setChatMode("general")}
            disabled={
              loading || historyLoading || sessionBusy
            }
            aria-pressed={chatMode === "general"}
          >
            General AI
          </button>
        </div>

        <p className="chat-mode-description">
          {chatMode === "auto" &&
            "Automatically selects the appropriate AI response."}

          {chatMode === "knowledge" &&
            "Searches your indexed documents and websites."}

          {chatMode === "general" &&
            "General AI conversations with knowledge safeguards."}
        </p>
      </div>

      <form
        className="input-container"
        onSubmit={handleSubmit}
      >
        <textarea
          value={question}
          onChange={(event) =>
            setQuestion(event.target.value)
          }
          placeholder="Ask a question about your documents or websites..."
          maxLength={1000}
          rows={2}
          disabled={
            loading || historyLoading || sessionBusy
          }
          onKeyDown={(event) => {
            if (
              event.key === "Enter" &&
              !event.shiftKey &&
              !event.nativeEvent.isComposing
            ) {
              event.preventDefault();
              handleSubmit(event);
            }
          }}
        />

        <button
          className="send-button"
          type="submit"
          disabled={
            loading ||
            historyLoading ||
            sessionBusy ||
            !question.trim()
          }
        >
          {loading ? "Thinking..." : "Send"}
        </button>
      </form>

        </section>
</div>

<footer>
  Powered by FastAPI, React, PostgreSQL,
  ChromaDB and Ollama
</footer>
    </div>
  );
}

export default App;
