import math
import re
from collections.abc import Sequence

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> set[str]:
    """Extract normalized alphanumeric tokens longer than 2 characters."""
    return {token for token in _TOKEN_RE.findall(text.lower()) if len(token) > 2}


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not vec_a or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def rank_chunks(
    query: str,
    chunks: list[str],
    top_k: int = 3,
    query_embedding: Sequence[float] | None = None,
    chunk_embeddings: Sequence[Sequence[float]] | None = None,
) -> list[str]:
    """Rank knowledge chunks by term-overlap and optional cosine similarity."""
    if top_k <= 0 or not chunks:
        return []

    query_tokens = _tokenize(query)
    use_embeddings = (
        query_embedding is not None
        and chunk_embeddings is not None
        and len(chunk_embeddings) == len(chunks)
    )

    scored: list[tuple[float, int, str]] = []
    for idx, raw_chunk in enumerate(chunks):
        chunk = raw_chunk.strip() if raw_chunk else ""
        if not chunk:
            continue

        chunk_tokens = _tokenize(chunk)
        overlap_score = (
            len(query_tokens & chunk_tokens) / len(query_tokens)
            if query_tokens
            else 0.0
        )

        if use_embeddings and query_embedding is not None and chunk_embeddings is not None:
            cos_score = max(0.0, cosine_similarity(query_embedding, chunk_embeddings[idx]))
            score = 0.7 * cos_score + 0.3 * overlap_score
        else:
            score = overlap_score

        if score > 0.0:
            scored.append((score, idx, chunk))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [item[2] for item in scored[:top_k]]
