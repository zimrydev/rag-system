
import logging

import requests

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from services.rag_service import answer_question
from services.vector_store import get_chunk_count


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
    allow_methods=["GET", "POST"],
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


@app.post("/api/chat")
def chat(request: ChatRequest):

    if not request.question.strip():

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:

        result = answer_question(
            question=request.question,
            top_k=request.top_k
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

        logger.exception("RAG processing failed")

        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing your question."
        )
