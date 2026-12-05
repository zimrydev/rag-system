
from sentence_transformers import SentenceTransformer


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_model = None


def get_embedding_model():
    global _model

    if _model is None:
        print("Loading embedding model...")

        _model = SentenceTransformer(
            MODEL_NAME,
            device="cpu"
        )

        print("Embedding model loaded successfully.")

    return _model


def generate_embeddings(
    texts: list[str]
) -> list[list[float]]:

    if not texts:
        return []

    model = get_embedding_model()

    embeddings = model.encode(
        texts,
        batch_size=16,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    return embeddings.tolist()


def generate_query_embedding(
    query: str
) -> list[float]:

    if not query.strip():
        raise ValueError("Query cannot be empty.")

    return generate_embeddings([query])[0]
