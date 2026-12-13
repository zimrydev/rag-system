import unittest
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import delete

from main import app
from database.connection import SessionLocal
from database.models import ChatSession
from services.history_service import save_chat_turn


class SessionAPITests(unittest.TestCase):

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
    # Helper function
    # ----------------------------------------------

    def make_session(self, title="New Chat"):
        response = self.client.post(
            "/api/sessions",
            json={"title": title},
        )

        self.assertEqual(response.status_code, 201)

        data = response.json()

        self.created_session_ids.append(uuid.UUID(data["id"]))

        return data

    # ----------------------------------------------
    # Session API tests
    # ----------------------------------------------

    def test_01_create_session(self):
        data = self.make_session()

        self.assertEqual(data["title"], "New Chat")
        self.assertIn("id", data)
        self.assertIn("created_at", data)
        self.assertIn("updated_at", data)

    def test_02_create_custom_title(self):
        data = self.make_session("Telecom Research")

        self.assertEqual(
            data["title"],
            "Telecom Research",
        )

    def test_03_list_sessions(self):
        first = self.make_session("First Chat")
        second = self.make_session("Second Chat")

        response = self.client.get("/api/sessions")

        self.assertEqual(response.status_code, 200)

        ids = [session["id"] for session in response.json()]

        self.assertIn(first["id"], ids)
        self.assertIn(second["id"], ids)

        self.assertLess(
            ids.index(second["id"]),
            ids.index(first["id"]),
        )

    def test_04_get_session_details(self):
        session = self.make_session()

        response = self.client.get(f"/api/sessions/{session['id']}")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["id"], session["id"])
        self.assertEqual(data["messages"], [])

    def test_05_rename_session(self):
        session = self.make_session()

        response = self.client.patch(
            f"/api/sessions/{session['id']}",
            json={"title": "Updated Title"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["title"],
            "Updated Title",
        )

        response = self.client.get(f"/api/sessions/{session['id']}")

        self.assertEqual(
            response.json()["title"],
            "Updated Title",
        )

    def test_06_delete_session(self):
        session = self.make_session()

        response = self.client.delete(f"/api/sessions/{session['id']}")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["status"],
            "success",
        )

        response = self.client.get(f"/api/sessions/{session['id']}")

        self.assertEqual(response.status_code, 404)

    # ----------------------------------------------
    # Validation tests
    # ----------------------------------------------

    def test_07_blank_create_title(self):
        response = self.client.post(
            "/api/sessions",
            json={"title": "   "},
        )

        self.assertEqual(response.status_code, 400)

    def test_08_blank_rename_title(self):
        session = self.make_session()

        response = self.client.patch(
            f"/api/sessions/{session['id']}",
            json={"title": "   "},
        )

        self.assertEqual(response.status_code, 400)

    def test_09_oversized_title(self):
        response = self.client.post(
            "/api/sessions",
            json={"title": "A" * 201},
        )

        self.assertEqual(response.status_code, 422)

    def test_10_invalid_uuid(self):
        response = self.client.get("/api/sessions/invalid-id")

        self.assertEqual(response.status_code, 422)

    def test_11_missing_session(self):
        missing_id = uuid.uuid4()

        response = self.client.get(f"/api/sessions/{missing_id}")

        self.assertEqual(response.status_code, 404)

    def test_12_rename_missing_session(self):
        missing_id = uuid.uuid4()

        response = self.client.patch(
            f"/api/sessions/{missing_id}",
            json={"title": "New Title"},
        )

        self.assertEqual(response.status_code, 404)

    def test_13_delete_missing_session(self):
        missing_id = uuid.uuid4()

        response = self.client.delete(f"/api/sessions/{missing_id}")

        self.assertEqual(response.status_code, 404)

    # ----------------------------------------------
    # History retrieval test
    # ----------------------------------------------

    def test_14_retrieve_saved_messages(self):
        session = self.make_session()

        sources = [
            {
                "source_id": 1,
                "source": "telecom_test.pdf",
                "page": 1,
                "chunk_index": 0,
                "distance": 0.2312,
                "text": "Monthly Rental: Rs. 5,490",
            }
        ]

        with SessionLocal() as db:
            save_chat_turn(
                db=db,
                session_id=uuid.UUID(session["id"]),
                question="What is the monthly rental?",
                answer="Rs. 5,490",
                response_type="knowledge",
                sources=sources,
            )

        response = self.client.get(f"/api/sessions/{session['id']}")

        self.assertEqual(response.status_code, 200)

        data = response.json()
        messages = data["messages"]

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["role"], "assistant")

        self.assertEqual(
            messages[1]["content"],
            "Rs. 5,490",
        )

        self.assertEqual(
            messages[1]["response_type"],
            "knowledge",
        )

        self.assertEqual(
            messages[1]["sources"],
            sources,
        )

    # ----------------------------------------------
    # Browser CORS test
    # ----------------------------------------------

    def test_15_patch_cors(self):
        response = self.client.options(
            f"/api/sessions/{uuid.uuid4()}",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "PATCH",
                "Access-Control-Request-Headers": "content-type",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "PATCH",
            response.headers.get(
                "access-control-allow-methods",
                "",
            ),
        )

        self.assertEqual(
            response.headers.get("access-control-allow-origin"),
            "http://localhost:5173",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
