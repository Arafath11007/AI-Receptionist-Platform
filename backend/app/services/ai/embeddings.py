import hashlib
import math
from typing import Any

import httpx

from app.core.config import get_settings

GEMINI_EMBEDDING_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "text-embedding-004:embedContent"
)


def _normalize(vector: list[float]) -> list[float]:
    """L2-normalize a vector; return as-is if norm is zero."""
    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0.0:
        return vector
    return [v / norm for v in vector]


def _hash_embedding(text: str, dimensions: int) -> list[float]:
    """Generate a deterministic, L2-normalized pseudo-embedding from text."""
    values: list[float] = []
    counter = 0
    while len(values) < dimensions:
        digest = hashlib.sha256(f"{text}:{counter}".encode()).digest()
        for i in range(0, len(digest), 4):
            if len(values) >= dimensions:
                break
            chunk = int.from_bytes(digest[i : i + 4], "big", signed=False)
            # Map uint32 to [-1.0, 1.0]
            values.append((chunk / 2147483647.5) - 1.0)
        counter += 1
    return _normalize(values)


def embed_text(
    text: str,
    dimensions: int = 128,
    api_key: str | None = None,
) -> list[float]:
    """Embed text using Gemini text-embedding-004 or a deterministic offline hash vector."""
    if dimensions <= 0:
        raise ValueError("dimensions must be positive")

    key = get_settings().GEMINI_API_KEY if api_key is None else api_key
    if not key:
        return _hash_embedding(text, dimensions)

    payload: dict[str, Any] = {
        "model": "models/text-embedding-004",
        "content": {"parts": [{"text": text}]},
        "outputDimensionality": dimensions,
    }
    try:
        response = httpx.post(
            GEMINI_EMBEDDING_URL,
            params={"key": key},
            json=payload,
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()
        values = data.get("embedding", {}).get("values")
        if isinstance(values, list) and len(values) == dimensions:
            return _normalize([float(v) for v in values])
    except (httpx.HTTPError, ValueError, TypeError):
        pass

    return _hash_embedding(text, dimensions)
