import unittest
import uuid
from unittest.mock import patch

import requests

from fastapi.testclient import TestClient
from sqlalchemy import delete

from main import app
from database.connection import SessionLocal
from database.models import ChatSession


class PersistentChatAPITests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        self.created_session_ids = []

    def tearDown(self):
        try:
            if self.created_session_ids:
                with SessionLocal() as db:
                    db.execute(
                        delete(ChatSession).where(
                            ChatSession.id.in_(self.created_session_ids)
                        )
                    )
                    db.commit()
        finally:
            self.client.close()

    # ----------------------------------------------
    # Helper functions
    # ----------------------------------------------

    def make_session(self, title="New Chat"):
        response = self.client.post(
            "/api/sessions",
            json={"title": title},
        )

        self.assertEqual(response.status_code, 201)

        session_id = response.json()["id"]

        self.created_session_ids.append(uuid.UUID(session_id))

        return session_id

    def get_session(self, session_id):
        response = self.client.get(f"/api/sessions/{session_id}")

        self.assertEqual(response.status_code, 200)

        return response.json()

    def get_messages(self, session_id):
        return self.get_session(session_id)["messages"]

    def general_result(self):
        return {
            "question": "Hello",
            "answer": "Hello! How can I help you?",
            "response_type": "general",
            "sources": [],
        }

    def knowledge_result(self):
        return {
            "question": "What is the monthly rental?",
            "answer": "Rs. 5,490",
            "response_type": "knowledge",
            "sources": [
                {
                    "source_id": 1,
                    "source": "telecom_test.pdf",
                    "page": 1,
                    "chunk_index": 0,
                    "distance": 0.2312,
                    "text": "Monthly Rental: Rs. 5,490",
                },
                {
                    "source_id": 2,
                    "source": "telecom_test.pdf",
                    "page": 1,
                    "chunk_index": 1,
                    "distance": 0.3521,
                    "text": "Package Name: Nova Fiber 2026",
                },
            ],
        }

    # ----------------------------------------------
    # Backward compatibility
    # ----------------------------------------------

    @patch("main.process_chat")
    def test_01_stateless_chat(self, mock_chat):
        mock_chat.return_value = self.general_result()

        before = self.client.get("/api/sessions").json()

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "mode": "general",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data, self.general_result())
        self.assertNotIn("session_id", data)
        self.assertNotIn("user_message_id", data)

        after = self.client.get("/api/sessions").json()

        self.assertEqual(before, after)

    # ----------------------------------------------
    # Persistent conversation tests
    # ----------------------------------------------

    @patch("main.process_chat")
    def test_02_persistent_general_chat(self, mock_chat):
        session_id = self.make_session()

        mock_chat.return_value = self.general_result()

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "mode": "general",
                "session_id": session_id,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["session_id"], session_id)
        self.assertEqual(data["session_title"], "Hello")
        self.assertEqual(data["response_type"], "general")

        messages = self.get_messages(session_id)

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[0]["content"], "Hello")

        self.assertEqual(
            messages[1]["content"],
            self.general_result()["answer"],
        )

        self.assertEqual(messages[1]["sources"], [])

    @patch("main.process_chat")
    def test_03_persistent_knowledge_chat(self, mock_chat):
        session_id = self.make_session()

        result = self.knowledge_result()
        mock_chat.return_value = result

        response = self.client.post(
            "/api/chat",
            json={
                "question": result["question"],
                "mode": "knowledge",
                "session_id": session_id,
            },
        )

        self.assertEqual(response.status_code, 200)

        messages = self.get_messages(session_id)

        self.assertEqual(len(messages), 2)

        self.assertEqual(
            messages[1]["response_type"],
            "knowledge",
        )

        self.assertEqual(
            messages[1]["sources"],
            result["sources"],
        )

    @patch("main.process_chat")
    def test_04_saved_message_ids(self, mock_chat):
        session_id = self.make_session()

        mock_chat.return_value = self.general_result()

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "mode": "general",
                "session_id": session_id,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()
        messages = self.get_messages(session_id)

        self.assertEqual(
            data["user_message_id"],
            messages[0]["id"],
        )

        self.assertEqual(
            data["assistant_message_id"],
            messages[1]["id"],
        )

        self.assertNotEqual(
            data["user_message_id"],
            data["assistant_message_id"],
        )

    @patch("main.process_chat")
    def test_05_multiple_chat_turns(self, mock_chat):
        session_id = self.make_session()

        mock_chat.side_effect = [
            self.general_result(),
            self.knowledge_result(),
        ]

        first = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "mode": "general",
                "session_id": session_id,
            },
        )

        second = self.client.post(
            "/api/chat",
            json={
                "question": "What is the monthly rental?",
                "mode": "knowledge",
                "session_id": session_id,
            },
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)

        session = self.get_session(session_id)
        messages = session["messages"]

        self.assertEqual(session["title"], "Hello")
        self.assertEqual(len(messages), 4)

        self.assertEqual(
            [message["role"] for message in messages],
            ["user", "assistant", "user", "assistant"],
        )

    @patch("main.process_chat")
    def test_06_preserve_custom_title(self, mock_chat):
        session_id = self.make_session("Telecom Research")

        mock_chat.return_value = self.general_result()

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "mode": "general",
                "session_id": session_id,
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["session_title"],
            "Telecom Research",
        )

    # ----------------------------------------------
    # Input validation
    # ----------------------------------------------

    @patch("main.process_chat")
    def test_07_missing_session(self, mock_chat):
        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "session_id": str(uuid.uuid4()),
            },
        )

        self.assertEqual(response.status_code, 404)
        mock_chat.assert_not_called()

    @patch("main.process_chat")
    def test_08_invalid_uuid(self, mock_chat):
        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "session_id": "invalid-id",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_chat.assert_not_called()

    @patch("main.process_chat")
    def test_09_empty_question(self, mock_chat):
        session_id = self.make_session()

        response = self.client.post(
            "/api/chat",
            json={
                "question": "   ",
                "session_id": session_id,
            },
        )

        self.assertEqual(response.status_code, 400)
        mock_chat.assert_not_called()

        self.assertEqual(
            self.get_messages(session_id),
            [],
        )

    # ----------------------------------------------
    # AI failure handling
    # ----------------------------------------------

    @patch("main.process_chat")
    def test_10_ollama_timeout(self, mock_chat):
        session_id = self.make_session()

        mock_chat.side_effect = requests.exceptions.Timeout("Simulated timeout")

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "session_id": session_id,
            },
        )

        self.assertEqual(response.status_code, 504)

        self.assertEqual(
            self.get_messages(session_id),
            [],
        )

        self.assertEqual(
            self.get_session(session_id)["title"],
            "New Chat",
        )

    @patch("main.process_chat")
    def test_11_ollama_connection_failure(self, mock_chat):
        session_id = self.make_session()

        mock_chat.side_effect = requests.exceptions.ConnectionError(
            "Simulated connection failure"
        )

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "session_id": session_id,
            },
        )

        self.assertEqual(response.status_code, 503)

        self.assertEqual(
            self.get_messages(session_id),
            [],
        )

    # ----------------------------------------------
    # Transaction rollback
    # ----------------------------------------------

    @patch("main.process_chat")
    def test_12_database_rollback(self, mock_chat):
        session_id = self.make_session()

        result = self.knowledge_result()

        # Invalid evidence violates the NOT NULL
        # constraint in the real PostgreSQL database.
        result["sources"][1]["source"] = None

        mock_chat.return_value = result

        with patch("main.logger.exception"):
            response = self.client.post(
                "/api/chat",
                json={
                    "question": result["question"],
                    "mode": "knowledge",
                    "session_id": session_id,
                },
            )

        self.assertEqual(response.status_code, 500)

        session = self.get_session(session_id)

        self.assertEqual(session["messages"], [])
        self.assertEqual(session["title"], "New Chat")

    @patch("main.process_chat")
    def test_13_session_deleted_during_generation(
        self,
        mock_chat,
    ):
        session_id = self.make_session()

        def generate_after_deletion(**kwargs):
            with SessionLocal() as db:
                db.execute(
                    delete(ChatSession).where(ChatSession.id == uuid.UUID(session_id))
                )
                db.commit()

            return self.general_result()

        mock_chat.side_effect = generate_after_deletion

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "session_id": session_id,
            },
        )

        self.assertEqual(response.status_code, 404)

    @patch("main.process_chat")
    def test_14_recovery_after_failed_generation(
        self,
        mock_chat,
    ):
        session_id = self.make_session()

        mock_chat.side_effect = [
            requests.exceptions.Timeout("Simulated timeout"),
            self.general_result(),
        ]

        payload = {
            "question": "Hello",
            "mode": "general",
            "session_id": session_id,
        }

        failed = self.client.post(
            "/api/chat",
            json=payload,
        )

        self.assertEqual(failed.status_code, 504)

        successful = self.client.post(
            "/api/chat",
            json=payload,
        )

        self.assertEqual(successful.status_code, 200)

        self.assertEqual(
            len(self.get_messages(session_id)),
            2,
        )

    @patch("main.process_chat")
    def test_15_session_isolation(self, mock_chat):
        first_id = self.make_session("First Chat")
        second_id = self.make_session("Second Chat")

        mock_chat.return_value = self.general_result()

        response = self.client.post(
            "/api/chat",
            json={
                "question": "Hello",
                "mode": "general",
                "session_id": first_id,
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            len(self.get_messages(first_id)),
            2,
        )

        self.assertEqual(
            self.get_messages(second_id),
            [],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
