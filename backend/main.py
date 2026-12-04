
import requests

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="RAG Knowledge Assistant",
    version="1.0.0"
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

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5:1.5b"


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


@app.get("/")
def home():
    return {"message": "RAG Knowledge Assistant"}


@app.get("/health")
def health():
    return {"status": "running"}


@app.post("/api/chat")
def chat(request: ChatRequest):

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    payload = {
        "model": MODEL_NAME,
        "prompt": request.question,
        "stream": False,
        "options": {
            "num_ctx": 2048,
            "num_predict": 256
        }
    }

    try:
        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=180
        )

        response.raise_for_status()

        result = response.json()

        return {
            "question": request.question,
            "answer": result["response"]
        }

    except requests.exceptions.RequestException:
        raise HTTPException(
            status_code=503,
            detail="Unable to connect to the AI model."
        )
