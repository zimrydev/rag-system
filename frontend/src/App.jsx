
import { useState } from "react";

function App() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleChat = async () => {
    if (!question.trim()) return;

    setLoading(true);
    setError("");
    setAnswer("");

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/api/chat",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ question }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Request failed"
        );
      }

      setAnswer(data.answer);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 700, margin: "50px auto" }}>
      <h1>RAG Knowledge Assistant</h1>
      <p>Internship Project - Day 1</p>

      <textarea
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        placeholder="Ask a question..."
        rows={4}
        style={{ width: "100%", padding: 12 }}
      />

      <button
        onClick={handleChat}
        disabled={loading || !question.trim()}
        style={{ padding: 12, marginTop: 10 }}
      >
        {loading ? "Generating..." : "Ask AI"}
      </button>

      {error && <p style={{ color: "red" }}>{error}</p>}

      {answer && (
        <div style={{ marginTop: 20 }}>
          <h3>AI Answer</h3>
          <p style={{ whiteSpace: "pre-wrap" }}>
            {answer}
          </p>
        </div>
      )}
    </div>
  );
}

export default App;
