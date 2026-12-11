
import unittest
import uuid

from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from database.connection import engine, SessionLocal
from database.models import (
    ChatSession,
    ChatMessage,
    MessageSource,
)


class DatabaseModelTests(unittest.TestCase):

    def setUp(self):
        self.db = SessionLocal()

    def tearDown(self):
        # Roll back test data instead of saving it
        self.db.rollback()
        self.db.close()

    def create_session(self):
        session = ChatSession(
            title="Database Test Session"
        )

        self.db.add(session)
        self.db.flush()

        return session

    def test_01_required_tables(self):
        tables = set(
            inspect(engine).get_table_names()
        )

        self.assertTrue(
            {
                "chat_sessions",
                "chat_messages",
                "message_sources",
            }.issubset(tables)
        )

    def test_02_create_session(self):
        session = self.create_session()

        self.assertIsNotNone(session.id)
        self.assertEqual(
            session.title,
            "Database Test Session",
        )
        self.assertIsNotNone(session.created_at)

    def test_03_create_messages(self):
        session = self.create_session()

        user_message = ChatMessage(
            session_id=session.id,
            role="user",
            content="What is the monthly rental?",
        )

        assistant_message = ChatMessage(
            session_id=session.id,
            role="assistant",
            content="Rs. 3,750",
        )

        self.db.add_all([
            user_message,
            assistant_message,
        ])

        self.db.flush()

        messages = self.db.scalars(
            select(ChatMessage).where(
                ChatMessage.session_id == session.id
            )
        ).all()

        self.assertEqual(len(messages), 2)

    def test_04_store_source(self):
        session = self.create_session()

        message = ChatMessage(
            session_id=session.id,
            role="assistant",
            content="Rs. 3,750",
        )

        self.db.add(message)
        self.db.flush()

        source = MessageSource(
            message_id=message.id,
            source_id="1",
            source="sample.txt",
            page=1,
            chunk_index=0,
            distance=0.3209,
            evidence="Monthly Rental: Rs. 3,750",
            rank=1,
        )

        self.db.add(source)
        self.db.flush()

        saved_source = self.db.get(
            MessageSource,
            source.id,
        )

        self.assertEqual(
            saved_source.source,
            "sample.txt",
        )

        self.assertEqual(saved_source.rank, 1)

        self.assertIn(
            "3,750",
            saved_source.evidence,
        )

    def test_05_update_session_title(self):
        session = self.create_session()

        session.title = "Updated Test Title"

        self.db.flush()
        self.db.refresh(session)

        self.assertEqual(
            session.title,
            "Updated Test Title",
        )

    def test_06_invalid_message_role(self):
        session = self.create_session()

        message = ChatMessage(
            session_id=session.id,
            role="invalid_role",
            content="Invalid test message",
        )

        self.db.add(message)

        with self.assertRaises(IntegrityError):
            self.db.flush()

    def test_07_invalid_foreign_key(self):
        message = ChatMessage(
            session_id=uuid.uuid4(),
            role="user",
            content="Invalid session test",
        )

        self.db.add(message)

        with self.assertRaises(IntegrityError):
            self.db.flush()

    def test_08_cascade_delete(self):
        session = self.create_session()

        message = ChatMessage(
            session_id=session.id,
            role="assistant",
            content="Test answer",
        )

        self.db.add(message)
        self.db.flush()

        source = MessageSource(
            message_id=message.id,
            source_id="1",
            source="sample.txt",
            evidence="Test evidence",
            rank=1,
        )

        self.db.add(source)
        self.db.flush()

        session_id = session.id
        message_id = message.id
        source_id = source.id

        self.db.execute(
            text(
                "DELETE FROM chat_sessions "
                "WHERE id = :session_id"
            ),
            {"session_id": session_id},
        )

        self.db.expire_all()

        remaining_messages = self.db.scalars(
            select(ChatMessage).where(
                ChatMessage.id == message_id
            )
        ).all()

        remaining_sources = self.db.scalars(
            select(MessageSource).where(
                MessageSource.id == source_id
            )
        ).all()

        self.assertEqual(
            len(remaining_messages), 0
        )

        self.assertEqual(
            len(remaining_sources), 0
        )

    @classmethod
    def tearDownClass(cls):
        engine.dispose()


if __name__ == "__main__":
    unittest.main(verbosity=2)
