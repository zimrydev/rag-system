
import { useEffect, useRef, useState } from "react";
import "./App.css";
import DocumentUpload from "./components/DocumentUpload";
import WebsiteIngestion from "./components/WebsiteIngestion";
import KnowledgeManagement from "./components/KnowledgeManagement";
import SourceLink from "./components/SourceLink";
const API_URL = "http://127.0.0.1:8000";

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
  const messagesEndRef = useRef(null);

  useEffect(() => {
    checkBackend();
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

  async function handleSubmit(event) {
    event.preventDefault();

    const currentQuestion = question.trim();

    if (!currentQuestion || loading) {
      return;
    }

    setError("");
    setQuestion("");
    setLoading(true);

    setMessages((previous) => [
      ...previous,
      {
        role: "user",
        content: currentQuestion,
      },
    ]);

    try {
      const response = await fetch(`${API_URL}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
          body: JSON.stringify({
          question: currentQuestion,
          top_k: 3,
          mode: chatMode,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Unable to process your question."
        );
      }

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.answer,
          sources: data.sources || [],
          responseType: data.response_type || "knowledge",
        },
      ]);

      setConnected(true);
    } catch (err) {
      setError(err.message || "Something went wrong.");
      setQuestion(currentQuestion);
    } finally {
      setLoading(false);
      checkBackend();
    }
  }

  function clearConversation() {
    setMessages([]);
    setError("");
    setQuestion("");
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
          onClick={clearConversation}
          disabled={loading}
        >
          Clear Chat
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
            key={index}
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


        {loading && (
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
            disabled={loading}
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
            disabled={loading}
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
            disabled={loading}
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
          disabled={loading}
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
          disabled={loading || !question.trim()}
        >
          {loading ? "Thinking..." : "Send"}
        </button>
      </form>

      <footer>
        Powered by FastAPI, React, ChromaDB and Ollama
      </footer>
    </div>
  );
}

export default App;
