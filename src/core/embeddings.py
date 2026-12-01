"""High-performance local vector embeddings using FastEmbed ($0 token cost)."""

from __future__ import annotations

import logging
from typing import List, Optional
from fastembed import TextEmbedding

logger = logging.getLogger(__name__)

_model_instance: Optional[TextEmbedding] = None


def get_embedding_model() -> TextEmbedding:
    """Return a cached singleton TextEmbedding model (BAAI/bge-small-en-v1.5)."""
    global _model_instance
    if _model_instance is None:
        logger.info("Initializing FastEmbed BAAI/bge-small-en-v1.5 (384 dimensions)...")
        _model_instance = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    return _model_instance


def compute_embedding(text: str) -> List[float]:
    """Generate a 384-dimensional dense vector for a single text."""
    model = get_embedding_model()
    embeddings = list(model.embed([text]))
    return embeddings[0].tolist()


def compute_embeddings(texts: List[str]) -> List[List[float]]:
    """Generate 384-dimensional dense vectors for a batch of texts."""
    if not texts:
        return []
    model = get_embedding_model()
    embeddings = list(model.embed(texts))
    return [e.tolist() for e in embeddings]
