
export const API_URL = "http://127.0.0.1:8000";


// ----------------------------------------------
// Common API request handler
// ----------------------------------------------

export class ChatApiError extends Error {
  constructor(message, status = null) {
    super(message);

    this.name = "ChatApiError";
    this.status = status;
  }
}


async function request(path, options = {}) {
  let response;

  try {
    response = await fetch(
      `${API_URL}${path}`,
      options
    );
  } catch {
    throw new ChatApiError(
      "Unable to connect to the backend."
    );
  }

  let data;

  try {
    data = await response.json();
  } catch {
    throw new ChatApiError(
      "Invalid response from the backend.",
      response.status
    );
  }

  if (!response.ok) {
    const message =
      typeof data?.detail === "string"
        ? data.detail
        : `Request failed (HTTP ${response.status}).`;

    throw new ChatApiError(
      message,
      response.status
    );
  }

  return data;
}


// ----------------------------------------------
// Conversation management
// ----------------------------------------------

export function listSessions() {
  return request("/api/sessions");
}


export function createSession(title = "New Chat") {
  return request("/api/sessions", {
    method: "POST",

    headers: {
      "Content-Type": "application/json",
    },

    body: JSON.stringify({
      title,
    }),
  });
}


export function getSession(sessionId) {
  return request(
    `/api/sessions/${encodeURIComponent(sessionId)}`
  );
}


export function renameSession(sessionId, title) {
  return request(
    `/api/sessions/${encodeURIComponent(sessionId)}`,
    {
      method: "PATCH",

      headers: {
        "Content-Type": "application/json",
      },

      body: JSON.stringify({
        title,
      }),
    }
  );
}


export function deleteSession(sessionId) {
  return request(
    `/api/sessions/${encodeURIComponent(sessionId)}`,
    {
      method: "DELETE",
    }
  );
}


// ----------------------------------------------
// Chat requests
// ----------------------------------------------

export function sendChatMessage({
  question,
  sessionId = null,
  mode = "auto",
  topK = 3,
}) {
  const payload = {
    question,
    top_k: topK,
    mode,
  };

  if (sessionId) {
    payload.session_id = sessionId;
  }

  return request("/api/chat", {
    method: "POST",

    headers: {
      "Content-Type": "application/json",
    },

    body: JSON.stringify(payload),
  });
}


// ----------------------------------------------
// Normalize stored messages for React
// ----------------------------------------------

export function normalizeMessage(message) {
  return {
    id: message.id,
    role: message.role,
    content: message.content,

    responseType:
      message.response_type ??
      message.responseType ??
      null,

    sources: Array.isArray(message.sources)
      ? message.sources
      : [],

    createdAt:
      message.created_at ??
      message.createdAt ??
      null,
  };
}


export function normalizeMessages(messages) {
  if (!Array.isArray(messages)) {
    return [];
  }

  return messages.map(normalizeMessage);
}

export async function streamChatMessage({
  question,
  sessionId = null,
  mode = "auto",
  topK = 3,
  onStart,
  onToken,
}) {
  const payload = {
    question,
    top_k: topK,
    mode,
  };

  if (sessionId) {
    payload.session_id = sessionId;
  }

  let response;

  try {
    response = await fetch(
      `${API_URL}/api/chat/stream`,
      {
        method: "POST",

        headers: {
          "Content-Type": "application/json",
        },

        body: JSON.stringify(payload),
      }
    );
  } catch {
    throw new ChatApiError(
      "Unable to connect to the backend."
    );
  }

  if (!response.ok) {
    let data;

    try {
      data = await response.json();
    } catch {
      data = null;
    }

    throw new ChatApiError(
      typeof data?.detail === "string"
        ? data.detail
        : `Request failed (HTTP ${response.status}).`,
      response.status
    );
  }

  if (!response.body) {
    throw new ChatApiError(
      "Streaming response is unavailable."
    );
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();

  let buffer = "";
  let finalResult = null;

  function processLine(line) {
    if (!line.trim()) {
      return;
    }

    let event;

    try {
      event = JSON.parse(line);
    } catch {
      throw new ChatApiError(
        "Invalid streaming response."
      );
    }

    if (event.type === "start") {
      onStart?.(event.response_type);
    }

    if (event.type === "token") {
      onToken?.(event.content);
    }

    if (event.type === "done") {
      finalResult = event;
    }

    if (event.type === "error") {
      throw new ChatApiError(
        event.message ||
          "Streaming response failed.",
        event.status ?? null
      );
    }
  }

  try {
    while (true) {
      const { done, value } =
        await reader.read();

      if (done) {
        break;
      }

      buffer += decoder.decode(value, {
        stream: true,
      });

      const lines = buffer.split("\n");

      buffer = lines.pop() || "";

      for (const line of lines) {
        processLine(line);
      }
    }

    buffer += decoder.decode();

    if (buffer.trim()) {
      processLine(buffer);
    }

    if (!finalResult) {
      throw new ChatApiError(
        "The AI response ended unexpectedly."
      );
    }

    return finalResult;
  } finally {
    try {
      await reader.cancel();
    } catch {
      // The stream may already be closed.
    }

    reader.releaseLock();
  }
}
