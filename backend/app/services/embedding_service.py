import math
import os

from dotenv import load_dotenv

# Hosted Gemini embeddings: no PyTorch or local model in memory.
MODEL_NAME = "gemini-embedding-001"
VECTOR_SIZE = 384
BATCH_SIZE = 50


def _normalize(vector: list[float]) -> list[float]:
    magnitude = math.sqrt(sum(value * value for value in vector))
    return [value / magnitude for value in vector] if magnitude else list(vector)


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate 384-dimensional embeddings with the Gemini API."""
    if not texts:
        return []

    if any(not text.strip() for text in texts):
        raise ValueError("Text list cannot contain empty strings.")

    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY is not configured.")

    from google import genai
    from google.genai import types

    try:
        client = genai.Client(api_key=api_key, http_options={"timeout": 30000})
        embeddings = []

        for start in range(0, len(texts), BATCH_SIZE):
            response = client.models.embed_content(
                model=MODEL_NAME,
                contents=texts[start:start + BATCH_SIZE],
                config=types.EmbedContentConfig(output_dimensionality=VECTOR_SIZE),
            )
            embeddings.extend(_normalize(item.values) for item in response.embeddings)

    except Exception as error:
        raise ValueError(f"Gemini embedding failed: {error}") from error

    return embeddings
