import pytest

from app.errors import ErrorCode
from app.rag import EMBEDDING_DIM, EmbeddingDimensionError, FastEmbedProvider, checked_vectors
from tests.rag.fakes import HashEmbeddingProvider, WrongDimensionProvider


def test_wrong_dimension_is_rejected() -> None:
    with pytest.raises(EmbeddingDimensionError) as info:
        checked_vectors(WrongDimensionProvider().embed(["x"]))
    assert info.value.code is ErrorCode.INTERNAL
    assert "12" in info.value.message and str(EMBEDDING_DIM) in info.value.message
    assert len(checked_vectors([[0.5] * EMBEDDING_DIM])[0]) == EMBEDDING_DIM
    with pytest.raises(EmbeddingDimensionError):
        checked_vectors([[0.5] * EMBEDDING_DIM, [0.5] * 3])


def test_fake_provider_is_deterministic() -> None:
    provider = HashEmbeddingProvider()
    a, b = provider.embed(["cliente renda autonoma", "cliente renda autonoma"])
    assert a == b and len(a) == EMBEDDING_DIM
    assert provider.embed(["cliente renda autonoma"])[0] == a
    other = provider.embed(["politica de dados desatualizados"])[0]
    assert other != a
    assert abs(sum(x * x for x in a) - 1.0) < 1e-9  # L2-normalized


@pytest.mark.integration
def test_real_model_returns_384_dimensions(env_file_values: dict[str, str]) -> None:
    provider = FastEmbedProvider(
        env_file_values.get("EMBEDDING_MODEL")
        or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        env_file_values.get("EMBEDDING_CACHE_DIR") or None,
    )
    vectors = provider.embed(["Cliente pediu para reduzir a parcela.", "Politica de renegociacao."])
    assert len(vectors) == 2 and all(len(v) == EMBEDDING_DIM for v in vectors)
    assert vectors[0] != vectors[1]
    assert provider.embed(["Cliente pediu para reduzir a parcela."])[0] == pytest.approx(
        vectors[0], abs=1e-4
    )
