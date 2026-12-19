"""Embeddings with BGE-M3 through DeepInfra (design contract, Section 1).

DeepInfra has an OpenAI-compatible endpoint, so the openai package is used.
The model id comes from settings (embedding_model); BAAI/bge-m3 gives 1024
dimensions.
"""

import hashlib
import math
from typing import Protocol

from openai import OpenAI

DEEPINFRA_BASE_URL = "https://api.deepinfra.com/v1/openai"
DIMENSIONS = 1024
BATCH_SIZE = 64


class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class DeepInfraEmbedder:
    def __init__(self, api_key: str, model: str = "BAAI/bge-m3"):
        self.model = model
        self._client = OpenAI(api_key=api_key, base_url=DEEPINFRA_BASE_URL)

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start : start + BATCH_SIZE]
            response = self._client.embeddings.create(model=self.model, input=batch, encoding_format="float")
            vectors.extend(item.embedding for item in sorted(response.data, key=lambda item: item.index))
        for vector in vectors:
            if len(vector) != DIMENSIONS:
                raise ValueError(f"{self.model} returned {len(vector)} dimensions, expected {DIMENSIONS}")
        return vectors


class FakeEmbedder:
    """Deterministic vectors for tests: the same text always gives the same
    unit vector, and different texts are almost orthogonal. Never used for
    real data."""

    model = "fake"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    @staticmethod
    def _vector(text: str) -> list[float]:
        values: list[float] = []
        counter = 0
        while len(values) < DIMENSIONS:
            digest = hashlib.sha256(f"{counter}:{text}".encode()).digest()
            values.extend((byte - 127.5) / 127.5 for byte in digest)
            counter += 1
        values = values[:DIMENSIONS]
        norm = math.sqrt(sum(value * value for value in values))
        return [value / norm for value in values]


def to_pgvector(vector: list[float]) -> str:
    """Text form of a vector, cast with ::extensions.vector in SQL."""
    return "[" + ",".join(f"{value:.7g}" for value in vector) + "]"
