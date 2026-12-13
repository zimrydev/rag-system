import unittest

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from database.connection import SessionLocal, engine
from database.models import ChatSession, ChatMessage


class ResponseTypeTests(unittest.TestCase):

    def setUp(self):
        self.db = SessionLocal()

        self.session = ChatSession(title="Response Type Test")

        self.db.add(self.session)
        self.db.flush()

    def tearDown(self):
        self.db.rollback()
        self.db.close()

    def create_message(self, role, response_type):

        message = ChatMessage(
            session_id=self.session.id,
            role=role,
            content="Test message",
            response_type=response_type,
        )

        self.db.add(message)
        self.db.flush()

        return message

    def test_01_column_exists(self):

        columns = {
            column["name"] for column in inspect(engine).get_columns("chat_messages")
        }

        self.assertIn("response_type", columns)

    def test_02_general_response(self):

        message = self.create_message("assistant", "general")

        self.db.refresh(message)

        self.assertEqual(message.response_type, "general")

    def test_03_knowledge_response(self):

        message = self.create_message("assistant", "knowledge")

        self.db.refresh(message)

        self.assertEqual(message.response_type, "knowledge")

    def test_04_user_message_null(self):

        message = self.create_message("user", None)

        self.assertIsNone(message.response_type)

    def test_05_invalid_response_type(self):

        with self.assertRaises(IntegrityError):

            self.create_message("assistant", "invalid")

    def test_06_user_cannot_have_response_type(self):

        with self.assertRaises(IntegrityError):

            self.create_message("user", "general")

    def test_07_backward_compatibility(self):

        message = ChatMessage(
            session_id=self.session.id,
            role="assistant",
            content="Legacy assistant message",
        )

        self.db.add(message)
        self.db.flush()

        self.assertIsNone(message.response_type)

    @classmethod
    def tearDownClass(cls):
        engine.dispose()


if __name__ == "__main__":
    unittest.main(verbosity=2)
