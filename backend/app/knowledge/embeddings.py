from __future__ import annotations

import os

import httpx


class EmbeddingConfigurationError(RuntimeError):
    pass


class OpenAIEmbeddingProvider:
    """OpenAI-compatible embedding adapter; text-embedding-3-small returns 1536 dims."""

    def __init__(self, api_key: str | None = None, model: str | None = None,
                 base_url: str | None = None, timeout: float = 30.0):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.timeout = timeout

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not self.api_key:
            raise EmbeddingConfigurationError("OPENAI_API_KEY is required for semantic embeddings")
        if not texts:
            return []
        response = httpx.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": texts, "dimensions": 1536},
            timeout=self.timeout,
        )
        response.raise_for_status()
        rows = sorted(response.json()["data"], key=lambda row: row["index"])
        vectors = [row["embedding"] for row in rows]
        if len(vectors) != len(texts) or any(len(vector) != 1536 for vector in vectors):
            raise ValueError("Embedding provider returned an unexpected vector shape")
        return vectors



class LocalSentenceTransformerEmbeddingProvider:
    """Free local CPU/GPU embeddings padded to the repository's 1536-vector schema.

    The default all-mpnet-base-v2 model emits 768 dimensions. Zero-padding keeps
    cosine similarity unchanged while allowing the existing vector(1536) schema
    to be used without a hosted embedding API. Do not mix provider/model versions
    in the same index; re-embed documents when changing models.
    """

    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or os.getenv(
            "LOCAL_EMBEDDING_MODEL", "sentence-transformers/all-mpnet-base-v2"
        )
        self._model = None
        self._cache: dict[str, list[float]] = {}

    def _load(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        except ImportError as exc:
            raise EmbeddingConfigurationError(
                "Install the 'eval' extra to use local sentence-transformer embeddings"
            ) from exc
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        missing = list(dict.fromkeys(text for text in texts if text not in self._cache))
        if missing:
            try:
                vectors = self._load().encode(
                    missing, convert_to_numpy=True, normalize_embeddings=True
                )
            except Exception as exc:
                raise RuntimeError("Local sentence-transformer embedding failed") from exc
            for text_value, vector in zip(missing, vectors):
                values = [float(value) for value in vector]
                if len(values) > 1536:
                    raise ValueError("Local embedding dimension exceeds the pgvector schema")
                self._cache[text_value] = values + [0.0] * (1536 - len(values))
            if len(vectors) != len(missing):
                raise RuntimeError("Local embedding provider returned an unexpected vector count")
        return [list(self._cache[text_value]) for text_value in texts]
