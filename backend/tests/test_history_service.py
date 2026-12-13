
import unittest
import uuid

from sqlalchemy import select, delete, func
from sqlalchemy.exc import IntegrityError

from database.connection import SessionLocal
from database.models import (
    ChatSession,
    ChatMessage,
    MessageSource,
)

from services.history_service import (
    DEFAULT_TITLE,
    SessionNotFoundError,
    create_session,
    get_session,
    list_sessions,
    rename_session,
    delete_session,
    get_session_messages,
    get_session_details,
    save_chat_turn,
    generate_session_title,
)


class HistoryServiceTests(unittest.TestCase):

    def setUp(self):
        self.db = SessionLocal()
        self.created_session_ids = []

    def tearDown(self):
        try:
            self.db.rollback()

            if self.created_session_ids:
                self.db.execute(
                    delete(ChatSession).where(
                        ChatSession.id.in_(
                            self.created_session_ids
                        )
                    )
                )

                self.db.commit()

        finally:
            self.db.close()

    # ----------------------------------------------
    # Helper functions
    # ----------------------------------------------

    def make_session(self, title=DEFAULT_TITLE):
        result = create_session(
            self.db,
            title=title,
        )

        session_id = uuid.UUID(result["id"])

        self.created_session_ids.append(
            session_id
        )

        return session_id

    def sample_sources(self):
        return [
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
                "page": 2,
                "chunk_index": 0,
                "distance": 0.3401,
                "text": "Router Warranty: 18 months",
            },
        ]

    # ----------------------------------------------
    # Session management tests
    # ----------------------------------------------

    def test_01_create_session(self):
        session_id = self.make_session()

        session = get_session(
            self.db,
            session_id,
        )

        self.assertEqual(
            session.title,
            DEFAULT_TITLE,
        )

        self.assertIsNotNone(
            session.created_at
        )

        self.assertIsNotNone(
            session.updated_at
        )

    def test_02_create_custom_title(self):
        session_id = self.make_session(
            "Telecom Research"
        )

        session = get_session(
            self.db,
            session_id,
        )

        self.assertEqual(
            session.title,
            "Telecom Research",
        )

    def test_03_list_sessions(self):
        first_id = self.make_session(
            "First Test Chat"
        )

        second_id = self.make_session(
            "Second Test Chat"
        )

        sessions = list_sessions(self.db)

        ids = [
            session["id"]
            for session in sessions
        ]

        self.assertIn(str(first_id), ids)
        self.assertIn(str(second_id), ids)

        self.assertLess(
            ids.index(str(second_id)),
            ids.index(str(first_id)),
        )

    def test_04_session_details(self):
        session_id = self.make_session()

        result = get_session_details(
            self.db,
            session_id,
        )

        self.assertEqual(
            result["id"],
            str(session_id),
        )

        self.assertEqual(
            result["title"],
            DEFAULT_TITLE,
        )

        self.assertEqual(
            result["messages"],
            [],
        )

    def test_05_rename_session(self):
        session_id = self.make_session()

        result = rename_session(
            self.db,
            session_id,
            "Updated Chat Title",
        )

        self.assertEqual(
            result["title"],
            "Updated Chat Title",
        )

        self.db.expire_all()

        session = get_session(
            self.db,
            session_id,
        )

        self.assertEqual(
            session.title,
            "Updated Chat Title",
        )

    # ----------------------------------------------
    # Conversation persistence tests
    # ----------------------------------------------

    def test_06_save_general_turn(self):
        session_id = self.make_session()

        result = save_chat_turn(
            self.db,
            session_id=session_id,
            question="Hello",
            answer="Hello! How can I help you?",
            response_type="general",
        )

        self.assertEqual(
            result["session"]["title"],
            "Hello",
        )

        self.assertEqual(
            result["user_message"]["role"],
            "user",
        )

        self.assertIsNone(
            result["user_message"]["response_type"]
        )

        self.assertEqual(
            result["assistant_message"]["role"],
            "assistant",
        )

        self.assertEqual(
            result["assistant_message"]["response_type"],
            "general",
        )

        self.assertEqual(
            result["assistant_message"]["sources"],
            [],
        )

        messages = get_session_messages(
            self.db,
            session_id,
        )

        self.assertEqual(len(messages), 2)

    def test_07_save_knowledge_turn(self):
        session_id = self.make_session()

        sources = self.sample_sources()

        result = save_chat_turn(
            self.db,
            session_id=session_id,
            question="What is the monthly rental?",
            answer="Rs. 5,490",
            response_type="knowledge",
            sources=sources,
        )

        assistant = result["assistant_message"]

        self.assertEqual(
            assistant["response_type"],
            "knowledge",
        )

        self.assertEqual(
            assistant["content"],
            "Rs. 5,490",
        )

        self.assertEqual(
            assistant["sources"],
            sources,
        )

        messages = get_session_messages(
            self.db,
            session_id,
        )

        self.assertEqual(
            messages[1]["sources"],
            sources,
        )

    def test_08_message_order(self):
        session_id = self.make_session()

        save_chat_turn(
            self.db,
            session_id,
            "First question",
            "First answer",
            "general",
        )

        save_chat_turn(
            self.db,
            session_id,
            "Second question",
            "Second answer",
            "general",
        )

        messages = get_session_messages(
            self.db,
            session_id,
        )

        self.assertEqual(
            [m["content"] for m in messages],
            [
                "First question",
                "First answer",
                "Second question",
                "Second answer",
            ],
        )

        self.assertEqual(
            [m["role"] for m in messages],
            [
                "user",
                "assistant",
                "user",
                "assistant",
            ],
        )

    def test_09_source_ranking(self):
        session_id = self.make_session()

        result = save_chat_turn(
            self.db,
            session_id,
            "Test knowledge question",
            "Test knowledge answer",
            "knowledge",
            self.sample_sources(),
        )

        message_id = uuid.UUID(
            result["assistant_message"]["id"]
        )

        statement = (
            select(MessageSource)
            .where(
                MessageSource.message_id
                == message_id
            )
            .order_by(MessageSource.rank)
        )

        sources = self.db.scalars(
            statement
        ).all()

        self.assertEqual(
            [source.rank for source in sources],
            [1, 2],
        )

        self.assertEqual(
            [source.source_id for source in sources],
            ["1", "2"],
        )

    def test_10_preserve_custom_title(self):
        session_id = self.make_session(
            "My Custom Title"
        )

        save_chat_turn(
            self.db,
            session_id,
            "Hello",
            "Hi there!",
            "general",
        )

        save_chat_turn(
            self.db,
            session_id,
            "What is Python?",
            "A programming language.",
            "general",
        )

        session = get_session(
            self.db,
            session_id,
        )

        self.assertEqual(
            session.title,
            "My Custom Title",
        )

    def test_11_persistence_new_connection(self):
        session_id = self.make_session()

        save_chat_turn(
            self.db,
            session_id,
            "Persistent question",
            "Persistent answer",
            "knowledge",
            self.sample_sources(),
        )

        with SessionLocal() as new_db:
            result = get_session_details(
                new_db,
                session_id,
            )

            self.assertEqual(
                len(result["messages"]),
                2,
            )

            self.assertEqual(
                result["messages"][1]["content"],
                "Persistent answer",
            )

            self.assertEqual(
                result["messages"][1]["sources"],
                self.sample_sources(),
            )

    # ----------------------------------------------
    # Validation and failure handling
    # ----------------------------------------------

    def test_12_invalid_titles(self):
        session_id = self.make_session()

        for title in ["", "   ", "A" * 201]:
            with self.subTest(title=title):
                with self.assertRaises(ValueError):
                    create_session(
                        self.db,
                        title,
                    )

                with self.assertRaises(ValueError):
                    rename_session(
                        self.db,
                        session_id,
                        title,
                    )

    def test_13_invalid_chat_turns(self):
        session_id = self.make_session()

        invalid_turns = [
            ("", "Answer", "general", []),
            ("Question", "", "general", []),
            ("Question", "Answer", "invalid", []),
            (
                "Question",
                "Answer",
                "general",
                self.sample_sources(),
            ),
        ]

        for question, answer, mode, sources in invalid_turns:
            with self.subTest(
                question=question,
                mode=mode,
            ):
                with self.assertRaises(ValueError):
                    save_chat_turn(
                        self.db,
                        session_id,
                        question,
                        answer,
                        mode,
                        sources,
                    )

        messages = get_session_messages(
            self.db,
            session_id,
        )

        self.assertEqual(messages, [])

    def test_14_missing_session(self):
        missing_id = uuid.uuid4()

        with self.assertRaises(
            SessionNotFoundError
        ):
            get_session(
                self.db,
                missing_id,
            )

        with self.assertRaises(
            SessionNotFoundError
        ):
            rename_session(
                self.db,
                missing_id,
                "New Title",
            )

        with self.assertRaises(
            SessionNotFoundError
        ):
            delete_session(
                self.db,
                missing_id,
            )

        with self.assertRaises(
            SessionNotFoundError
        ):
            get_session_messages(
                self.db,
                missing_id,
            )

        with self.assertRaises(
            SessionNotFoundError
        ):
            save_chat_turn(
                self.db,
                missing_id,
                "Question",
                "Answer",
                "general",
            )

    def test_15_transaction_rollback(self):
        session_id = self.make_session()

        invalid_sources = [
            self.sample_sources()[0],
            {
                "source_id": 2,
                "source": None,
                "text": "Invalid evidence",
            },
        ]

        with self.assertRaises(IntegrityError):
            save_chat_turn(
                self.db,
                session_id,
                "Rollback test question",
                "Rollback test answer",
                "knowledge",
                invalid_sources,
            )

        self.db.expire_all()

        messages = get_session_messages(
            self.db,
            session_id,
        )

        self.assertEqual(messages, [])

        session = get_session(
            self.db,
            session_id,
        )

        self.assertEqual(
            session.title,
            DEFAULT_TITLE,
        )

        # Verify the database session remains usable.
        result = save_chat_turn(
            self.db,
            session_id,
            "Recovery question",
            "Recovery answer",
            "general",
        )

        self.assertEqual(
            result["assistant_message"]["content"],
            "Recovery answer",
        )

    def test_16_cascade_delete(self):
        session_id = self.make_session()

        result = save_chat_turn(
            self.db,
            session_id,
            "Test question",
            "Test answer",
            "knowledge",
            self.sample_sources(),
        )

        assistant_id = uuid.UUID(
            result["assistant_message"]["id"]
        )

        deleted = delete_session(
            self.db,
            session_id,
        )

        self.assertEqual(
            deleted["status"],
            "success",
        )

        with SessionLocal() as new_db:
            session = new_db.get(
                ChatSession,
                session_id,
            )

            self.assertIsNone(session)

            message_count = new_db.scalar(
                select(func.count())
                .select_from(ChatMessage)
                .where(
                    ChatMessage.session_id
                    == session_id
                )
            )

            source_count = new_db.scalar(
                select(func.count())
                .select_from(MessageSource)
                .where(
                    MessageSource.message_id
                    == assistant_id
                )
            )

            self.assertEqual(message_count, 0)
            self.assertEqual(source_count, 0)

    def test_17_automatic_title(self):
        self.assertEqual(
            generate_session_title(
                "  What   is RAG?  "
            ),
            "What is RAG?",
        )

        self.assertEqual(
            generate_session_title(""),
            DEFAULT_TITLE,
        )

        long_title = generate_session_title(
            "A" * 100
        )

        self.assertEqual(
            len(long_title),
            60,
        )

        self.assertTrue(
            long_title.endswith("...")
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
