"""Test helpers: a deterministic bag-of-words embedding provider with 384 dimensions."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence

from app.rag.models import EMBEDDING_DIM


class HashEmbeddingProvider:
    """Hashes each word to a dimension and L2-normalizes: similar texts are close, offline."""

    dimension = EMBEDDING_DIM

    def __init__(self) -> None:
        self.calls = 0

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        return [self._one(text) for text in texts]

    @staticmethod
    def _one(text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            index = int(hashlib.sha256(word.encode()).hexdigest(), 16) % EMBEDDING_DIM
            vector[index] += 1.0
        norm = math.sqrt(sum(x * x for x in vector)) or 1.0
        return [x / norm for x in vector]


class WrongDimensionProvider:
    dimension = 12

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[0.1] * 12 for _ in texts]
