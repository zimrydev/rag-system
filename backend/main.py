import json

from fastapi.responses import StreamingResponse

from services.streaming_service import process_chat_stream
import uuid
from typing import Literal
from services.document_view_service import view_document
from services.replacement_service import replace_document, reindex_website
from services.knowledge_service import get_knowledge_summary

from services.website_service import ingest_website, DuplicateWebsiteError

from services.website_loader import WebsiteValidationError

import logging

import requests

from fastapi import (
    FastAPI,
    HTTPException,
    File,
    UploadFile,
    Query,
    Depends,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database.connection import get_db, SessionLocal
from database.models import ChatSession

from services.history_service import (
    DEFAULT_TITLE,
    SessionNotFoundError,
    create_session,
    list_sessions,
    get_session_details,
    rename_session,
    delete_session,
    save_chat_turn,
    get_session_messages,
)
from services.chat_service import process_chat
from services.vector_store import get_chunk_count

from services.upload_service import (
    upload_and_ingest,
    UploadValidationError,
    DuplicateFileError,
    FileTooLargeError,
)
from services.deletion_service import (
    delete_document,
    delete_website,
    SourceNotFoundError,
    SourceValidationError,
)

logger = logging.getLogger(__name__)


app = FastAPI(
    title="RAG Knowledge Assistant",
    description="A local document-based RAG system.",
    version="2.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)

# --------------------------------------------------
# Conversation history request and response models
# --------------------------------------------------


class SessionCreateRequest(BaseModel):
    title: str = Field(
        default=DEFAULT_TITLE,
        max_length=200,
    )


class SessionRenameRequest(BaseModel):
    title: str = Field(
        max_length=200,
    )


class SessionResponse(BaseModel):
    id: uuid.UUID
    title: str
    created_at: str
    updated_at: str


class MessageSourceResponse(BaseModel):
    source_id: int | str
    source: str
    page: int | None
    chunk_index: int | None
    distance: float | None
    text: str


class ChatMessageResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    response_type: Literal["general", "knowledge"] | None
    created_at: str
    sources: list[MessageSourceResponse]


class SessionDetailsResponse(SessionResponse):
    messages: list[ChatMessageResponse]


class SessionDeletionResponse(BaseModel):
    id: uuid.UUID
    status: str
    message: str


class ChatRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=1000,
    )

    top_k: int = Field(
        default=3,
        ge=1,
        le=5,
    )

    mode: Literal[
        "auto",
        "general",
        "knowledge",
    ] = "knowledge"

    session_id: uuid.UUID | None = None


class WebsiteRequest(BaseModel):

    url: str = Field(min_length=1, max_length=2048)


class KnowledgeSourceResponse(BaseModel):
    source: str
    source_type: str
    chunk_count: int = Field(ge=1)


class KnowledgeSummaryResponse(BaseModel):
    total_sources: int = Field(ge=0)
    total_documents: int = Field(ge=0)
    total_websites: int = Field(ge=0)
    total_unknown_sources: int = Field(ge=0)
    total_chunks: int = Field(ge=0)
    ungrouped_chunks: int = Field(ge=0)
    sources: list[KnowledgeSourceResponse]


class DocumentDeletionResponse(BaseModel):
    source: str
    source_type: str
    deleted_chunks: int = Field(ge=0)
    file_existed: bool
    file_deleted: bool
    cleanup_pending: bool
    remaining_chunks: int = Field(ge=0)
    status: str
    message: str


class WebsiteDeletionResponse(BaseModel):
    source: str
    source_type: str
    deleted_chunks: int = Field(ge=0)
    remaining_chunks: int = Field(ge=0)
    status: str
    message: str


class ReplacementResponse(BaseModel):

    source: str
    source_type: str

    previous_chunks: int = Field(ge=0)
    new_chunks: int = Field(ge=1)
    removed_stale_chunks: int = Field(ge=0)
    remaining_chunks: int = Field(ge=0)

    status: str
    message: str


class DocumentReplacementResponse(ReplacementResponse):

    file_size_bytes: int = Field(ge=1)
    cleanup_pending: bool


@app.get("/")
def home():

    return {"message": "RAG Knowledge Assistant", "version": "2.0.0"}


@app.get("/health")
def health():

    return {"status": "running"}


@app.get("/api/stats")
def get_stats():

    try:

        return {"stored_chunks": get_chunk_count()}

    except Exception:

        logger.exception("Failed to read database statistics")

        raise HTTPException(
            status_code=500, detail="Unable to read database statistics."
        )


@app.get(
    "/api/sources",
    response_model=KnowledgeSummaryResponse,
    tags=["Knowledge Management"],
    summary="List indexed knowledge sources",
)
def get_sources():
    """
    Return all indexed documents and websites,
    including source types and chunk counts.
    """

    return get_knowledge_summary()


@app.delete(
    "/api/sources/document",
    response_model=DocumentDeletionResponse,
    tags=["Knowledge Management"],
    summary="Delete an indexed document",
)
def delete_document_endpoint(source: str = Query(..., min_length=1, max_length=255)):
    """
    Remove all chunks belonging to a document
    and remove its uploaded file if present.
    """

    try:

        return delete_document(source)

    except SourceNotFoundError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except SourceValidationError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except Exception as exc:

        logger.exception("Document deletion failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "Document deletion failed. "
                "Check backend logs and knowledge inventory."
            ),
        ) from exc


@app.delete(
    "/api/sources/website",
    response_model=WebsiteDeletionResponse,
    tags=["Knowledge Management"],
    summary="Delete an indexed website",
)
def delete_website_endpoint(source: str = Query(..., min_length=1, max_length=2048)):
    """
    Remove all indexed chunks belonging
    to a website source.
    """

    try:

        return delete_website(source)

    except SourceNotFoundError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except SourceValidationError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except Exception as exc:

        logger.exception("Website deletion failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "Website deletion failed. "
                "Check backend logs and knowledge inventory."
            ),
        ) from exc


@app.post("/api/chat")
def chat(request: ChatRequest):

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    try:
        # Step 1: Validate session and load recent history.
        history = []

        if request.session_id is not None:

            with SessionLocal() as db:

                session = db.get(
                    ChatSession,
                    request.session_id,
                )

                if session is None:
                    raise SessionNotFoundError("Chat session not found.")

                # Load the last four conversation messages.
                history = get_session_messages(
                    db,
                    request.session_id,
                )[-4:]

        # Step 2: Generate context-aware AI response.
        # No PostgreSQL transaction is held here.

        if history:
            result = process_chat(
                question=request.question,
                top_k=request.top_k,
                mode=request.mode,
                history=history,
            )
        else:
            result = process_chat(
                question=request.question,
                top_k=request.top_k,
                mode=request.mode,
            )

        # Step 3: Preserve backward compatibility.
        if request.session_id is None:
            return result

        # Step 4: Save the completed conversation.
        with SessionLocal() as db:

            saved_turn = save_chat_turn(
                db=db,
                session_id=request.session_id,
                question=result["question"],
                answer=result["answer"],
                response_type=result["response_type"],
                sources=result.get("sources", []),
            )

        # Step 5: Return answer and saved identifiers.
        return {
            **result,
            "session_id": str(request.session_id),
            "session_title": saved_turn["session"]["title"],
            "user_message_id": saved_turn["user_message"]["id"],
            "assistant_message_id": saved_turn["assistant_message"]["id"],
        }

    except SessionNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except requests.exceptions.Timeout as error:
        raise HTTPException(
            status_code=504,
            detail="The AI model took too long to respond.",
        ) from error

    except requests.exceptions.RequestException as error:
        raise HTTPException(
            status_code=503,
            detail="Unable to communicate with Ollama.",
        ) from error

    except Exception as error:
        logger.exception("Chat processing failed")

        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing your question.",
        ) from error


@app.post("/api/upload", status_code=201)
def upload_document(file: UploadFile = File(...)):

    try:

        return upload_and_ingest(file)

    except FileTooLargeError as error:

        raise HTTPException(status_code=413, detail=str(error))

    except DuplicateFileError as error:

        raise HTTPException(status_code=409, detail=str(error))

    except (UploadValidationError, ValueError) as error:

        raise HTTPException(status_code=400, detail=str(error))

    except Exception:

        logger.exception("Document upload failed")

        raise HTTPException(
            status_code=500, detail="Unable to process the uploaded document."
        )

    finally:

        file.file.close()


@app.post(
    "/api/ingest-url",
    responses={
        400: {"description": "Invalid website"},
        409: {"description": "Website already indexed"},
        502: {"description": "Website request failed"},
        504: {"description": "Website request timed out"},
    },
)
def ingest_url(request: WebsiteRequest):

    try:

        return ingest_website(request.url)

    except DuplicateWebsiteError as error:

        raise HTTPException(status_code=409, detail=str(error)) from error

    except WebsiteValidationError as error:

        raise HTTPException(status_code=400, detail=str(error)) from error

    except requests.exceptions.Timeout as error:

        raise HTTPException(
            status_code=504, detail="Website request timed out."
        ) from error

    except requests.exceptions.RequestException as error:

        raise HTTPException(
            status_code=502, detail="Unable to retrieve website content."
        ) from error

    except ValueError as error:

        raise HTTPException(status_code=400, detail=str(error)) from error


@app.put(
    "/api/sources/document",
    response_model=DocumentReplacementResponse,
    tags=["Knowledge Management"],
    summary="Replace an indexed document",
)
def replace_document_endpoint(
    source: str = Query(..., min_length=1, max_length=150), file: UploadFile = File(...)
):

    try:

        return replace_document(source, file)

    except SourceNotFoundError as error:

        raise HTTPException(status_code=404, detail=str(error)) from error

    except FileTooLargeError as error:

        raise HTTPException(status_code=413, detail=str(error)) from error

    except (SourceValidationError, UploadValidationError, ValueError) as error:

        raise HTTPException(status_code=400, detail=str(error)) from error

    except Exception as error:

        logger.exception("Document replacement failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "Document replacement failed. "
                "Check backend logs and knowledge inventory."
            ),
        ) from error

    finally:

        file.file.close()


@app.post(
    "/api/sources/website/reindex",
    response_model=ReplacementResponse,
    tags=["Knowledge Management"],
    summary="Refresh indexed website content",
)
def reindex_website_endpoint(request: WebsiteRequest):

    try:

        return reindex_website(request.url)

    except SourceNotFoundError as error:

        raise HTTPException(status_code=404, detail=str(error)) from error

    except (SourceValidationError, WebsiteValidationError, ValueError) as error:

        raise HTTPException(status_code=400, detail=str(error)) from error

    except requests.exceptions.Timeout as error:

        raise HTTPException(
            status_code=504, detail="Website request timed out."
        ) from error

    except requests.exceptions.RequestException as error:

        raise HTTPException(
            status_code=502, detail="Unable to retrieve updated website content."
        ) from error

    except Exception as error:

        logger.exception("Website re-indexing failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "Website re-indexing failed. "
                "Check backend logs and knowledge inventory."
            ),
        ) from error


# Document viewing endpoint
@app.get(
    "/api/documents/view",
    tags=["Knowledge Management"],
    summary="View an indexed document",
    responses={
        200: {
            "description": "Document preview",
            "content": {"application/pdf": {}, "text/plain": {}, "text/html": {}},
        },
        400: {"description": "Invalid document"},
        404: {"description": "Document not found"},
        500: {"description": "Document viewing failed"},
    },
)
def view_document_endpoint(source: str = Query(..., min_length=1, max_length=150)):

    try:

        return view_document(source)

    except SourceNotFoundError as error:

        raise HTTPException(status_code=404, detail=str(error)) from error

    except (SourceValidationError, UploadValidationError) as error:

        raise HTTPException(status_code=400, detail=str(error)) from error

    except FileNotFoundError as error:

        raise HTTPException(
            status_code=404, detail="Original document file was not found."
        ) from error

    except Exception:

        logger.exception("Document viewing failed")

        raise HTTPException(status_code=500, detail="Unable to display the document.")


# ==================================================
# Conversation History APIs
# ==================================================


@app.post(
    "/api/sessions",
    status_code=201,
    response_model=SessionResponse,
    tags=["Conversation History"],
    summary="Create a new conversation",
)
def create_session_endpoint(
    request: SessionCreateRequest,
    db: Session = Depends(get_db),
):
    try:
        return create_session(
            db,
            title=request.title,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        logger.exception("Session creation failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to create conversation.",
        ) from error


@app.get(
    "/api/sessions",
    response_model=list[SessionResponse],
    tags=["Conversation History"],
    summary="List saved conversations",
)
def list_sessions_endpoint(
    db: Session = Depends(get_db),
):
    try:
        return list_sessions(db)

    except Exception as error:
        logger.exception("Session listing failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve conversations.",
        ) from error


@app.get(
    "/api/sessions/{session_id}",
    response_model=SessionDetailsResponse,
    tags=["Conversation History"],
    summary="Retrieve a conversation and its messages",
)
def get_session_endpoint(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    try:
        return get_session_details(
            db,
            session_id,
        )

    except SessionNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except Exception as error:
        logger.exception("Session retrieval failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve conversation.",
        ) from error


@app.patch(
    "/api/sessions/{session_id}",
    response_model=SessionResponse,
    tags=["Conversation History"],
    summary="Rename a conversation",
)
def rename_session_endpoint(
    session_id: uuid.UUID,
    request: SessionRenameRequest,
    db: Session = Depends(get_db),
):
    try:
        return rename_session(
            db,
            session_id,
            request.title,
        )

    except SessionNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        logger.exception("Session rename failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to rename conversation.",
        ) from error


@app.delete(
    "/api/sessions/{session_id}",
    response_model=SessionDeletionResponse,
    tags=["Conversation History"],
    summary="Delete a conversation and its messages",
)
def delete_session_endpoint(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    try:
        return delete_session(
            db,
            session_id,
        )

    except SessionNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except Exception as error:
        logger.exception("Session deletion failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to delete conversation.",
        ) from error


@app.post("/api/chat/stream")
def chat_stream(request: ChatRequest):

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    history = []

    # Validate session and load history before streaming.
    try:

        if request.session_id is not None:

            with SessionLocal() as db:

                session = db.get(
                    ChatSession,
                    request.session_id,
                )

                if session is None:
                    raise SessionNotFoundError("Chat session not found.")

                history = get_session_messages(
                    db,
                    request.session_id,
                )[-4:]

    except SessionNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except Exception as error:
        logger.exception("Unable to load streaming chat history")

        raise HTTPException(
            status_code=500,
            detail="Unable to load conversation.",
        ) from error

    def encode_event(event: dict) -> str:
        return (
            json.dumps(
                event,
                ensure_ascii=False,
            )
            + "\n"
        )

    def generate_events():

        try:

            for event in process_chat_stream(
                question=request.question,
                top_k=request.top_k,
                mode=request.mode,
                history=history,
            ):

                if event["type"] == "done":

                    # Save only a completed answer.
                    if request.session_id is not None:

                        with SessionLocal() as db:

                            saved_turn = save_chat_turn(
                                db=db,
                                session_id=request.session_id,
                                question=event["question"],
                                answer=event["answer"],
                                response_type=event["response_type"],
                                sources=event["sources"],
                            )

                        event = {
                            **event,
                            "session_id": str(request.session_id),
                            "session_title": saved_turn["session"]["title"],
                            "user_message_id": saved_turn["user_message"]["id"],
                            "assistant_message_id": saved_turn["assistant_message"][
                                "id"
                            ],
                        }

                yield encode_event(event)

        except SessionNotFoundError:

            yield encode_event(
                {
                    "type": "error",
                    "message": "Chat session not found.",
                    "status": 404,
                }
            )

        except requests.exceptions.Timeout:

            yield encode_event(
                {
                    "type": "error",
                    "message": "The AI model took too long to respond.",
                    "status": 504,
                }
            )

        except requests.exceptions.RequestException:

            yield encode_event(
                {
                    "type": "error",
                    "message": "Unable to communicate with Ollama.",
                    "status": 503,
                }
            )

        except Exception:

            logger.exception("Streaming chat failed")

            yield encode_event(
                {
                    "type": "error",
                    "message": "Unable to complete the AI response.",
                    "status": 500,
                }
            )

    return StreamingResponse(
        generate_events(),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
