
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from database.models import (
    ChatSession,
    ChatMessage,
    MessageSource,
    utc_now,
)


DEFAULT_TITLE = "New Chat"
MAX_TITLE_LENGTH = 200
AUTO_TITLE_LENGTH = 60

VALID_RESPONSE_TYPES = {"general", "knowledge"}


class SessionNotFoundError(Exception):
    """Raised when a chat session does not exist."""


# --------------------------------------------------
# Serialization
# --------------------------------------------------


def serialize_session(session: ChatSession) -> dict:
    return {
        "id": str(session.id),
        "title": session.title,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
    }


def serialize_source(source: MessageSource) -> dict:
    source_id = source.source_id

    return {
        "source_id": (
            int(source_id)
            if source_id.isdecimal()
            else source_id
        ),
        "source": source.source,
        "page": source.page,
        "chunk_index": source.chunk_index,
        "distance": source.distance,
        "text": source.evidence,
    }


def serialize_message(message: ChatMessage) -> dict:
    return {
        "id": str(message.id),
        "session_id": str(message.session_id),
        "role": message.role,
        "content": message.content,
        "response_type": message.response_type,
        "created_at": message.created_at.isoformat(),
        "sources": [
            serialize_source(source)
            for source in message.sources
        ],
    }


# --------------------------------------------------
# Title management
# --------------------------------------------------


def normalize_title(title: str) -> str:
    title = title.strip()

    if not title:
        raise ValueError("Session title cannot be empty.")

    if len(title) > MAX_TITLE_LENGTH:
        raise ValueError(
            "Session title cannot exceed 200 characters."
        )

    return title


def generate_session_title(question: str) -> str:
    title = " ".join(question.split())

    if not title:
        return DEFAULT_TITLE

    if len(title) > AUTO_TITLE_LENGTH:
        title = (
            title[:AUTO_TITLE_LENGTH - 3].rstrip()
            + "..."
        )

    return title


# --------------------------------------------------
# Session management
# --------------------------------------------------


def create_session(
    db: Session,
    title: str = DEFAULT_TITLE,
) -> dict:
    title = normalize_title(title)

    try:
        session = ChatSession(title=title)

        db.add(session)
        db.flush()

        result = serialize_session(session)

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise


def get_session(
    db: Session,
    session_id: uuid.UUID,
) -> ChatSession:
    session = db.get(ChatSession, session_id)

    if session is None:
        raise SessionNotFoundError(
            "Chat session not found."
        )

    return session


def list_sessions(db: Session) -> list[dict]:
    statement = select(ChatSession).order_by(
        ChatSession.updated_at.desc(),
        ChatSession.id.desc(),
    )

    sessions = db.scalars(statement).all()

    return [
        serialize_session(session)
        for session in sessions
    ]


def rename_session(
    db: Session,
    session_id: uuid.UUID,
    title: str,
) -> dict:
    title = normalize_title(title)

    try:
        session = get_session(db, session_id)

        session.title = title
        session.updated_at = utc_now()

        db.flush()

        result = serialize_session(session)

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise


def delete_session(
    db: Session,
    session_id: uuid.UUID,
) -> dict:
    try:
        session = get_session(db, session_id)

        db.delete(session)
        db.commit()

        return {
            "id": str(session_id),
            "status": "success",
            "message": "Chat session deleted successfully.",
        }

    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# Message retrieval
# --------------------------------------------------


def get_session_messages(
    db: Session,
    session_id: uuid.UUID,
) -> list[dict]:
    get_session(db, session_id)

    statement = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .options(
            selectinload(ChatMessage.sources)
        )
        .order_by(
            ChatMessage.created_at.asc(),
            ChatMessage.id.asc(),
        )
    )

    messages = db.scalars(statement).all()

    return [
        serialize_message(message)
        for message in messages
    ]


def get_session_details(
    db: Session,
    session_id: uuid.UUID,
) -> dict:
    session = get_session(db, session_id)

    result = serialize_session(session)

    result["messages"] = get_session_messages(
        db,
        session_id,
    )

    return result


# --------------------------------------------------
# Save completed conversation turn
# --------------------------------------------------


def save_chat_turn(
    db: Session,
    session_id: uuid.UUID,
    question: str,
    answer: str,
    response_type: str,
    sources: list[dict] | None = None,
) -> dict:
    question = question.strip()
    answer = answer.strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    if not answer:
        raise ValueError("Answer cannot be empty.")

    if response_type not in VALID_RESPONSE_TYPES:
        raise ValueError("Invalid response type.")

    sources = sources or []

    if response_type == "general" and sources:
        raise ValueError(
            "General responses cannot contain RAG sources."
        )

    try:
        # Lock the session during the write transaction.
        statement = (
            select(ChatSession)
            .where(ChatSession.id == session_id)
            .with_for_update()
        )

        session = db.scalars(statement).one_or_none()

        if session is None:
            raise SessionNotFoundError(
                "Chat session not found."
            )

        # Determine whether this is the first message.
        existing_message = db.scalar(
            select(ChatMessage.id)
            .where(
                ChatMessage.session_id == session_id
            )
            .limit(1)
        )

        now = utc_now()

        user_message = ChatMessage(
            session_id=session_id,
            role="user",
            content=question,
            response_type=None,
            created_at=now,
        )

        assistant_message = ChatMessage(
            session_id=session_id,
            role="assistant",
            content=answer,
            response_type=response_type,
            created_at=now + timedelta(microseconds=1),
        )

        db.add_all([
            user_message,
            assistant_message,
        ])

        db.flush()

        # Preserve retrieved evidence and ranking.
        for rank, source in enumerate(sources, start=1):
            message_source = MessageSource(
                message_id=assistant_message.id,
                source_id=str(
                    source.get("source_id", rank)
                ),
                source=source["source"],
                page=source.get("page"),
                chunk_index=source.get("chunk_index"),
                distance=source.get("distance"),
                evidence=source.get("text", ""),
                rank=rank,
            )

            db.add(message_source)

        # Generate a title only for the first turn.
        if (
            existing_message is None
            and session.title == DEFAULT_TITLE
        ):
            session.title = generate_session_title(
                question
            )

        session.updated_at = assistant_message.created_at

        db.flush()

        result = {
            "session": serialize_session(session),
            "user_message": serialize_message(
                user_message
            ),
            "assistant_message": serialize_message(
                assistant_message
            ),
        }

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise
