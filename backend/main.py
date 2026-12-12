from typing import Literal
from services.document_view_service import view_document
from services.replacement_service import (
    replace_document,
    reindex_website
)
from services.knowledge_service import get_knowledge_summary

from services.website_service import (
    ingest_website,
    DuplicateWebsiteError
)

from services.website_loader import (
    WebsiteValidationError
)

import logging

import requests

from fastapi import FastAPI, HTTPException, File, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from services.chat_service import process_chat
from services.vector_store import get_chunk_count

from services.upload_service import (
    upload_and_ingest,
    UploadValidationError,
    DuplicateFileError,
    FileTooLargeError
)
from services.deletion_service import (
    delete_document, delete_website,
    SourceNotFoundError,
    SourceValidationError
)
logger = logging.getLogger(__name__)


app = FastAPI(
    title="RAG Knowledge Assistant",
    description="A local document-based RAG system.",
    version="2.0.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"]
)


class ChatRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=1000
    )

    top_k: int = Field(
        default=3,
        ge=1,
        le=5
    )

    mode: Literal[
        "auto",
        "general",
        "knowledge"
    ] = "knowledge"


class WebsiteRequest(BaseModel):

    url: str = Field(
        min_length=1,
        max_length=2048
    )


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


class DocumentReplacementResponse(
    ReplacementResponse
):

    file_size_bytes: int = Field(ge=1)
    cleanup_pending: bool


@app.get("/")
def home():

    return {
        "message": "RAG Knowledge Assistant",
        "version": "2.0.0"
    }


@app.get("/health")
def health():

    return {
        "status": "running"
    }


@app.get("/api/stats")
def get_stats():

    try:

        return {
            "stored_chunks": get_chunk_count()
        }

    except Exception:

        logger.exception("Failed to read database statistics")

        raise HTTPException(
            status_code=500,
            detail="Unable to read database statistics."
        )


@app.get(
    "/api/sources",
    response_model=KnowledgeSummaryResponse,
    tags=["Knowledge Management"],
    summary="List indexed knowledge sources"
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
    summary="Delete an indexed document"
)
def delete_document_endpoint(
    source: str = Query(
        ...,
        min_length=1,
        max_length=255
    )
):
    """
    Remove all chunks belonging to a document
    and remove its uploaded file if present.
    """

    try:

        return delete_document(source)

    except SourceNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc

    except SourceValidationError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        logger.exception("Document deletion failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "Document deletion failed. "
                "Check backend logs and knowledge inventory."
            )
        ) from exc


@app.delete(
    "/api/sources/website",
    response_model=WebsiteDeletionResponse,
    tags=["Knowledge Management"],
    summary="Delete an indexed website"
)
def delete_website_endpoint(
    source: str = Query(
        ...,
        min_length=1,
        max_length=2048
    )
):
    """
    Remove all indexed chunks belonging
    to a website source.
    """

    try:

        return delete_website(source)

    except SourceNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc

    except SourceValidationError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        logger.exception("Website deletion failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "Website deletion failed. "
                "Check backend logs and knowledge inventory."
            )
        ) from exc


@app.post("/api/chat")
def chat(request: ChatRequest):

    if not request.question.strip():

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:

        result = process_chat(
            question=request.question,
            top_k=request.top_k,
            mode=request.mode
        )

        return result

    except requests.exceptions.Timeout:

        raise HTTPException(
            status_code=504,
            detail="The AI model took too long to respond."
        )

    except requests.exceptions.RequestException:

        raise HTTPException(
            status_code=503,
            detail="Unable to communicate with Ollama."
        )

    except Exception:

        logger.exception("Chat processing failed")

        raise HTTPException(
            status_code=500,
            detail=(
                "An error occurred while "
                "processing your question."
            )
        )



@app.post("/api/upload", status_code=201)
def upload_document(file: UploadFile = File(...)):

    try:

        return upload_and_ingest(file)

    except FileTooLargeError as error:

        raise HTTPException(
            status_code=413,
            detail=str(error)
        )

    except DuplicateFileError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    except (UploadValidationError, ValueError) as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        logger.exception("Document upload failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to process the uploaded document."
        )

    finally:

        file.file.close()


@app.post(
    "/api/ingest-url",
    responses={
        400: {"description": "Invalid website"},
        409: {"description": "Website already indexed"},
        502: {"description": "Website request failed"},
        504: {"description": "Website request timed out"}
    }
)
def ingest_url(request: WebsiteRequest):

    try:

        return ingest_website(request.url)

    except DuplicateWebsiteError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    except WebsiteValidationError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except requests.exceptions.Timeout as error:

        raise HTTPException(
            status_code=504,
            detail="Website request timed out."
        ) from error

    except requests.exceptions.RequestException as error:

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve website content."
        ) from error

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error


@app.put(
    "/api/sources/document",
    response_model=DocumentReplacementResponse,
    tags=["Knowledge Management"],
    summary="Replace an indexed document"
)
def replace_document_endpoint(
    source: str = Query(
        ...,
        min_length=1,
        max_length=150
    ),
    file: UploadFile = File(...)
):

    try:

        return replace_document(
            source,
            file
        )

    except SourceNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except FileTooLargeError as error:

        raise HTTPException(
            status_code=413,
            detail=str(error)
        ) from error

    except (
        SourceValidationError,
        UploadValidationError,
        ValueError
    ) as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:

        logger.exception(
            "Document replacement failed."
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Document replacement failed. "
                "Check backend logs and knowledge inventory."
            )
        ) from error

    finally:

        file.file.close()


@app.post(
    "/api/sources/website/reindex",
    response_model=ReplacementResponse,
    tags=["Knowledge Management"],
    summary="Refresh indexed website content"
)
def reindex_website_endpoint(
    request: WebsiteRequest
):

    try:

        return reindex_website(
            request.url
        )

    except SourceNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except (
        SourceValidationError,
        WebsiteValidationError,
        ValueError
    ) as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except requests.exceptions.Timeout as error:

        raise HTTPException(
            status_code=504,
            detail="Website request timed out."
        ) from error

    except requests.exceptions.RequestException as error:

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve updated website content."
        ) from error

    except Exception as error:

        logger.exception(
            "Website re-indexing failed."
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Website re-indexing failed. "
                "Check backend logs and knowledge inventory."
            )
        ) from error
# Document viewing endpoint
@app.get(
    "/api/documents/view",
    tags=["Knowledge Management"],
    summary="View an indexed document",
    responses={
        200: {
            "description": "Document preview",
            "content": {
                "application/pdf": {},
                "text/plain": {},
                "text/html": {}
            }
        },
        400: {"description": "Invalid document"},
        404: {"description": "Document not found"},
        500: {"description": "Document viewing failed"}
    }
)
def view_document_endpoint(
    source: str = Query(
        ...,
        min_length=1,
        max_length=150
    )
):

    try:

        return view_document(source)

    except SourceNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except (
        SourceValidationError,
        UploadValidationError
    ) as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except FileNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail="Original document file was not found."
        ) from error

    except Exception:

        logger.exception(
            "Document viewing failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to display the document."
        )
