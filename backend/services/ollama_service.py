
import requests


OLLAMA_BASE_URL = "http://localhost:11434"

OLLAMA_CHAT_URL = f"{OLLAMA_BASE_URL}/api/chat"

MODEL_NAME = "qwen2.5:1.5b"

REQUEST_TIMEOUT = 180


def chat_with_ollama(
    messages: list[dict],
    temperature: float = 0.3,
    max_tokens: int = 256,
    context_size: int = 2048,
) -> str:
    """
    Generate a chat response using the local Ollama model.
    """

    if not messages:
        raise ValueError("Messages cannot be empty.")

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "keep_alive": "5m",
        "options": {
            "temperature": temperature,
            "num_ctx": context_size,
            "num_predict": max_tokens,
        },
    }

    response = requests.post(
        OLLAMA_CHAT_URL,
        json=payload,
        timeout=REQUEST_TIMEOUT,
    )

    response.raise_for_status()

    result = response.json()

    content = result.get("message", {}).get("content")

    if not isinstance(content, str) or not content.strip():
        raise ValueError(
            "Ollama returned an empty or invalid response."
        )

    return content.strip()
