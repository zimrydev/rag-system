
from services.conversation_service import (
    generate_conversation_response
)


def main():

    history = []

    questions = [
        "Hi! My name is Zimry.",
        "I am developing a RAG system for my internship.",
        "What is my name?",
        "What project am I working on?",
        "Explain how my project works in simple words.",
        "Thank you for helping me.",
    ]

    for question in questions:

        answer = generate_conversation_response(
            question=question,
            history=history
        )

        print("\n" + "=" * 60)
        print(f"User: {question}")
        print(f"Assistant: {answer}")

        history.append({
            "role": "user",
            "content": question
        })

        history.append({
            "role": "assistant",
            "content": answer
        })

    print("\nConversation demo completed.")


if __name__ == "__main__":
    main()
