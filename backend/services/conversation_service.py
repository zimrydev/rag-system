
from services.ollama_service import chat_with_ollama


SYSTEM_PROMPT = """
You are a friendly and helpful RAG Knowledge Assistant.

Your capabilities:
- Have natural conversations with users.
- Answer general educational questions.
- Explain technical concepts clearly.
- Help users understand general topics.

Your application also supports searching indexed
documents and websites in knowledge mode.

Rules:
1. Respond naturally and professionally.
2. Keep answers clear and concise.
   Prefer 50 to 120 words unless more detail is necessary.
   Complete your answer without unfinished sentences.
3. Do not invent company-specific facts, prices,
   reference codes, contracts, or policies.
4. If company-specific information is requested,
   explain that knowledge mode is required.
5. Do not claim to have searched documents or websites
   when no retrieved evidence has been provided.
6. If you are unsure about a fact, acknowledge it.
7. Use conversation history when it is provided.
8. Do not claim to remember information permanently.
9. Your name is RAG Knowledge Assistant.
""".strip()


def generate_conversation_response(
    question: str,
    history: list[dict] | None = None,
) -> str:
    """
    Generate a natural AI response with optional history.
    """

    question = question.strip()

    if not question:
        raise ValueError("Question cannot be empty.")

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
                messages.append({
                    "role": role,
                    "content": content[-500:],
                })

    messages.append({
        "role": "user",
        "content": question,
    })

    return chat_with_ollama(
        messages=messages,
        temperature=0.4,
        max_tokens=384,
        context_size=2048,
    )
