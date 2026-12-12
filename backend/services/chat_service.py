
from services.intent_service import (
    classify_intent,
    requires_knowledge,
    GENERAL,
    KNOWLEDGE,
)

from services.conversation_service import (
    generate_conversation_response,
)

from services.rag_service import answer_question


VALID_MODES = {
    "auto",
    "general",
    "knowledge",
}


def process_chat(
    question: str,
    top_k: int = 3,
    mode: str = "auto",
    history: list[dict] | None = None,
) -> dict:
    """
    Process a message using general AI or knowledge RAG.
    """

    question = question.strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    if mode not in VALID_MODES:
        raise ValueError("Invalid chat mode.")

    if not 1 <= top_k <= 5:
        raise ValueError("top_k must be between 1 and 5.")

    # Determine the response route.
    if mode == "knowledge":
        intent = KNOWLEDGE

    elif mode == "general":
        # Preserve safeguards for explicit company questions.
        intent = (
            KNOWLEDGE
            if requires_knowledge(question)
            else GENERAL
        )

    else:
        intent = classify_intent(question)

    # General AI conversation.
    if intent == GENERAL:

        answer = generate_conversation_response(
            question=question,
            history=history,
        )

        return {
            "question": question,
            "answer": answer,
            "response_type": GENERAL,
            "sources": [],
        }

    # Existing document and website RAG pipeline.
    result = answer_question(
        question=question,
        top_k=top_k,
    )

    result["response_type"] = KNOWLEDGE

    return result
