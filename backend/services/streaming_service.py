import json
import requests

from collections.abc import Iterator

from services.intent_service import (
    classify_intent,
    requires_knowledge,
    GENERAL,
    KNOWLEDGE,
)

from services.context_service import resolve_question

from services.conversation_service import SYSTEM_PROMPT

from services.ollama_service import (
    OLLAMA_CHAT_URL,
    MODEL_NAME,
    REQUEST_TIMEOUT,
)

from services.rag_service import (
    OLLAMA_URL,
    NO_ANSWER,
    build_context,
    build_prompt,
)

from services.evidence_service import (
    resolve_evidence,
    is_missing_named_entity,
    find_missing_attributes,
)

from services.vector_store import search_chunks

# -----------------------------------------
# Read real streaming responses from Ollama
# -----------------------------------------


def stream_ollama(
    url: str,
    payload: dict,
    chat_format: bool = False,
) -> Iterator[str]:

    payload = {
        **payload,
        "stream": True,
    }

    completed = False

    with requests.post(
        url,
        json=payload,
        stream=True,
        timeout=(10, REQUEST_TIMEOUT),
    ) as response:

        response.raise_for_status()

        for line in response.iter_lines():

            if not line:
                continue

            data = json.loads(line)

            if data.get("error"):
                raise RuntimeError(data["error"])

            if chat_format:
                token = data.get("message", {}).get("content", "")
            else:
                token = data.get("response", "")

            if isinstance(token, str) and token:
                yield token

            if data.get("done") is True:
                completed = True
                break

    if not completed:
        raise RuntimeError("Ollama stream ended unexpectedly.")


# -----------------------------------------
# General AI streaming
# -----------------------------------------


def stream_general_response(
    question: str,
    history: list[dict] | None = None,
) -> Iterator[str]:

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        }
    ]

    if history:
        for message in history[-4:]:

            role = message.get("role")
            content = message.get("content")

            if (
                role in {"user", "assistant"}
                and isinstance(content, str)
                and content.strip()
            ):
                messages.append(
                    {
                        "role": role,
                        "content": content[-500:],
                    }
                )

    messages.append(
        {
            "role": "user",
            "content": question,
        }
    )

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "keep_alive": "5m",
        "options": {
            "temperature": 0.4,
            "num_ctx": 2048,
            "num_predict": 384,
        },
    }

    yield from stream_ollama(
        url=OLLAMA_CHAT_URL,
        payload=payload,
        chat_format=True,
    )


# -----------------------------------------
# Prepare knowledge retrieval
# -----------------------------------------


def prepare_knowledge_response(
    question: str,
    top_k: int,
) -> tuple[str | None, list[dict]]:

    evidence = resolve_evidence(question)

    if is_missing_named_entity(
        question,
        evidence,
    ):
        return None, []

    retrieved_chunks = search_chunks(
        question,
        top_k=top_k,
        where=evidence["where"],
    )

    if not retrieved_chunks:
        return None, []

    if len(evidence["matched_entities"]) == 1:

        missing_attributes = find_missing_attributes(
            question,
            retrieved_chunks,
        )

        if missing_attributes:
            return None, []

    context = build_context(retrieved_chunks)

    prompt = build_prompt(
        question,
        context,
    )

    sources = []

    for index, chunk in enumerate(
        retrieved_chunks,
        start=1,
    ):
        sources.append(
            {
                "source_id": index,
                "source": chunk["source"],
                "page": chunk["page"],
                "chunk_index": chunk["chunk_index"],
                "distance": round(chunk["distance"], 4),
                "text": chunk["text"],
            }
        )

    return prompt, sources


# -----------------------------------------
# Knowledge AI streaming
# -----------------------------------------


def stream_knowledge_response(
    prompt: str,
) -> Iterator[str]:

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "options": {
            "temperature": 0.1,
            "num_ctx": 2048,
            "num_predict": 256,
        },
    }

    yield from stream_ollama(
        url=OLLAMA_URL,
        payload=payload,
    )


# -----------------------------------------
# Main streaming chat service
# -----------------------------------------


def process_chat_stream(
    question: str,
    top_k: int = 3,
    mode: str = "auto",
    history: list[dict] | None = None,
) -> Iterator[dict]:

    question = question.strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    if mode not in {"auto", "general", "knowledge"}:
        raise ValueError("Invalid chat mode.")

    if not 1 <= top_k <= 5:
        raise ValueError("top_k must be between 1 and 5.")

    resolved_question = question

    if history and mode != "general":
        resolved_question = resolve_question(
            question=question,
            history=history,
        )

    # Determine response type.
    if mode == "knowledge":
        intent = KNOWLEDGE

    elif mode == "general":
        intent = KNOWLEDGE if requires_knowledge(question) else GENERAL

    else:
        intent = classify_intent(resolved_question)

    yield {
        "type": "start",
        "response_type": intent,
    }

    sources = []

    if intent == GENERAL:

        tokens = stream_general_response(
            question=question,
            history=history,
        )

    else:

        prompt, sources = prepare_knowledge_response(
            question=resolved_question,
            top_k=top_k,
        )

        if prompt is None:
            tokens = iter([NO_ANSWER])
        else:
            tokens = stream_knowledge_response(prompt)

    answer_parts = []

    for token in tokens:

        answer_parts.append(token)

        yield {
            "type": "token",
            "content": token,
        }

    answer = "".join(answer_parts).strip()

    if not answer:
        raise RuntimeError("Ollama returned an empty response.")

    yield {
        "type": "done",
        "question": question,
        "answer": answer,
        "response_type": intent,
        "sources": sources,
    }
