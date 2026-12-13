
import test from "node:test";
import assert from "node:assert/strict";

import {
  API_URL,
  ChatApiError,
  listSessions,
  createSession,
  getSession,
  renameSession,
  deleteSession,
  sendChatMessage,
  normalizeMessage,
  normalizeMessages,
} from "../src/services/chatApi.js";


const SESSION_ID =
  "12345678-1234-4234-8234-123456789012";


function mockResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,

    headers: {
      "Content-Type": "application/json",
    },
  });
}


// ----------------------------------------------
// Session management
// ----------------------------------------------

test("01 - List sessions", async (t) => {
  const sessions = [
    {
      id: SESSION_ID,
      title: "Test Chat",
    },
  ];

  t.mock.method(
    globalThis,
    "fetch",
    async (url) => {
      assert.equal(
        url,
        `${API_URL}/api/sessions`
      );

      return mockResponse(sessions);
    }
  );

  assert.deepEqual(
    await listSessions(),
    sessions
  );
});


test("02 - Create session", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async (url, options) => {
      assert.equal(
        url,
        `${API_URL}/api/sessions`
      );

      assert.equal(options.method, "POST");

      assert.deepEqual(
        JSON.parse(options.body),
        { title: "New Chat" }
      );

      return mockResponse(
        {
          id: SESSION_ID,
          title: "New Chat",
        },
        201
      );
    }
  );

  const session = await createSession();

  assert.equal(session.id, SESSION_ID);
});


test("03 - Get session details", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async (url) => {
      assert.equal(
        url,
        `${API_URL}/api/sessions/${SESSION_ID}`
      );

      return mockResponse({
        id: SESSION_ID,
        messages: [],
      });
    }
  );

  const session = await getSession(SESSION_ID);

  assert.deepEqual(session.messages, []);
});


test("04 - Rename session", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async (url, options) => {
      assert.equal(
        url,
        `${API_URL}/api/sessions/${SESSION_ID}`
      );

      assert.equal(options.method, "PATCH");

      assert.deepEqual(
        JSON.parse(options.body),
        { title: "Renamed Chat" }
      );

      return mockResponse({
        id: SESSION_ID,
        title: "Renamed Chat",
      });
    }
  );

  const session = await renameSession(
    SESSION_ID,
    "Renamed Chat"
  );

  assert.equal(session.title, "Renamed Chat");
});


test("05 - Delete session", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async (url, options) => {
      assert.equal(
        url,
        `${API_URL}/api/sessions/${SESSION_ID}`
      );

      assert.equal(options.method, "DELETE");

      return mockResponse({
        status: "success",
      });
    }
  );

  const result = await deleteSession(SESSION_ID);

  assert.equal(result.status, "success");
});


// ----------------------------------------------
// Chat requests
// ----------------------------------------------

test("06 - Persistent chat payload", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async (url, options) => {
      assert.equal(
        url,
        `${API_URL}/api/chat`
      );

      assert.equal(options.method, "POST");

      assert.deepEqual(
        JSON.parse(options.body),
        {
          question: "Hello",
          top_k: 3,
          mode: "general",
          session_id: SESSION_ID,
        }
      );

      return mockResponse({
        answer: "Hello!",
        response_type: "general",
        session_id: SESSION_ID,
        sources: [],
      });
    }
  );

  const result = await sendChatMessage({
    question: "Hello",
    mode: "general",
    sessionId: SESSION_ID,
  });

  assert.equal(result.session_id, SESSION_ID);
});


test("07 - Stateless chat compatibility", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async (url, options) => {
      const payload = JSON.parse(options.body);

      assert.equal(
        "session_id" in payload,
        false
      );

      assert.equal(payload.mode, "auto");

      return mockResponse({
        answer: "Hello!",
      });
    }
  );

  const result = await sendChatMessage({
    question: "Hello",
  });

  assert.equal(result.answer, "Hello!");
});


// ----------------------------------------------
// Message normalization
// ----------------------------------------------

test("08 - Normalize knowledge message", () => {
  const sources = [
    {
      source_id: 1,
      source: "telecom_test.pdf",
      page: 1,
      chunk_index: 0,
      distance: 0.2312,
      text: "Monthly Rental: Rs. 5,490",
    },
  ];

  const message = normalizeMessage({
    id: "message-1",
    role: "assistant",
    content: "Rs. 5,490",
    response_type: "knowledge",
    sources,
    created_at: "2026-12-13T10:00:00Z",
  });

  assert.equal(
    message.responseType,
    "knowledge"
  );

  assert.deepEqual(message.sources, sources);

  assert.equal(
    message.createdAt,
    "2026-12-13T10:00:00Z"
  );
});


test("09 - Normalize general AI message", () => {
  const message = normalizeMessage({
    role: "assistant",
    content: "Hello!",
    response_type: "general",
  });

  assert.equal(message.responseType, "general");
  assert.deepEqual(message.sources, []);
});


test("10 - Normalize conversation messages", () => {
  const messages = normalizeMessages([
    {
      role: "user",
      content: "Hello",
    },
    {
      role: "assistant",
      content: "Hello!",
      response_type: "general",
    },
  ]);

  assert.equal(messages.length, 2);
  assert.equal(messages[0].role, "user");
  assert.equal(messages[1].role, "assistant");
  assert.equal(messages[1].responseType, "general");
});


test("11 - Handle invalid message collection", () => {
  assert.deepEqual(normalizeMessages(null), []);
  assert.deepEqual(normalizeMessages({}), []);
  assert.deepEqual(normalizeMessages(undefined), []);
});


// ----------------------------------------------
// API failure handling
// ----------------------------------------------

test("12 - Handle missing session", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async () =>
      mockResponse(
        { detail: "Session not found." },
        404
      )
  );

  await assert.rejects(
    () => getSession(SESSION_ID),
    (error) => {
      assert.ok(error instanceof ChatApiError);
      assert.equal(error.status, 404);

      assert.equal(
        error.message,
        "Session not found."
      );

      return true;
    }
  );
});


test("13 - Handle backend connection failure", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async () => {
      throw new TypeError("Failed to fetch");
    }
  );

  await assert.rejects(
    () => listSessions(),
    {
      name: "ChatApiError",
      message: "Unable to connect to the backend.",
    }
  );
});


test("14 - Handle invalid JSON response", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async () =>
      new Response("Invalid JSON", {
        status: 502,
      })
  );

  await assert.rejects(
    () => listSessions(),
    (error) => {
      assert.equal(error.status, 502);

      assert.equal(
        error.message,
        "Invalid response from the backend."
      );

      return true;
    }
  );
});


test("15 - Handle validation error", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async () =>
      mockResponse(
        {
          detail: [
            { msg: "Invalid input" },
          ],
        },
        422
      )
  );

  await assert.rejects(
    () => createSession("Invalid"),
    {
      name: "ChatApiError",
      message: "Request failed (HTTP 422).",
    }
  );
});
