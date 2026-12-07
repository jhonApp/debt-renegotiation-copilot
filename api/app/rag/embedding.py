"""Embedding port and its local ONNX implementation (ADR-004, ADR-014)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol

from app.errors import AppError, ErrorCode
from app.rag.models import EMBEDDING_DIM


class EmbeddingDimensionError(AppError):
    """A vector does not have the dimension of the `knowledge_chunks.embedding` column."""

    def __init__(self, got: int, expected: int = EMBEDDING_DIM) -> None:
        super().__init__(
            ErrorCode.INTERNAL, f"embedding has dimension {got}, expected {expected}"
        )


class EmbeddingProvider(Protocol):
    dimension: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


def checked_vectors(
    vectors: Sequence[Sequence[float]], expected: int = EMBEDDING_DIM
) -> list[list[float]]:
    """Return the vectors as lists after verifying every one has the expected dimension."""
    out: list[list[float]] = []
    for vector in vectors:
        if len(vector) != expected:
            raise EmbeddingDimensionError(len(vector), expected)
        out.append([float(x) for x in vector])
    return out


class FastEmbedProvider:
    """Local multilingual model through ONNX Runtime. The model loads on first use."""

    dimension = EMBEDDING_DIM

    def __init__(self, model_name: str, cache_dir: str | None = None) -> None:
        self._model_name = model_name
        self._cache_dir = cache_dir
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is None:
            from fastembed import TextEmbedding

            try:
                self._model = TextEmbedding(model_name=self._model_name, cache_dir=self._cache_dir)
            except Exception as exc:
                raise AppError(ErrorCode.INTERNAL, "embedding model could not be loaded") from exc
        return self._model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        model = self._load()
        try:
            vectors = [vector.tolist() for vector in model.embed(list(texts))]
        except Exception as exc:
            raise AppError(ErrorCode.INTERNAL, "embedding failed") from exc
        return checked_vectors(vectors, self.dimension)
